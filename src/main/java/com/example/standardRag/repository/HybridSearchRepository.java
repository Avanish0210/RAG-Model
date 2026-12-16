package com.example.standardRag.repository;


import org.springframework.ai.document.Document;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.jdbc.core.RowMapper;
import org.springframework.stereotype.Repository;
import tools.jackson.core.type.TypeReference;
import tools.jackson.databind.ObjectMapper;

import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Map;
import java.util.regex.Pattern;

@Repository
public class HybridSearchRepository {
    private static final Pattern WHITESPACE = Pattern.compile("\\s+");

    private final JdbcTemplate jdbcTemplate;
    private final ObjectMapper objectMapper;
    private final RowMapper<Document> documentRowMapper;

    public HybridSearchRepository(JdbcTemplate jdbcTemplate) {
        this.jdbcTemplate = jdbcTemplate;
        this.objectMapper = new ObjectMapper();
        this.documentRowMapper = (rs, rowNum) -> Document.builder()
                .id(rs.getString("id"))
                .text(rs.getString("content"))
                .metadata(readMetadata(rs.getString("metadata")))
                .score(rs.getDouble("score"))
                .build();
    }

    /**
     * Builds the keyword index entry for the chunks of one document version only, so that an
     * update does not re-process every older version of the document.
     */
    public void refreshSearchableText(String documentId, String userId, Integer version) {
        ensureSearchableTextColumn();
        jdbcTemplate.update("""
                        UPDATE vector_store
                        SET searchable_text = to_tsvector(
                            'english',
                            lower(regexp_replace(coalesce(content, ''), '\\s+', ' ', 'g'))
                        )
                        WHERE metadata ->> 'documentId' = ?
                          AND metadata ->> 'userId' = ?
                          AND coalesce(metadata ->> 'version', '') = ?
                        """,
                documentId,
                userId,
                String.valueOf(version)
        );
    }

    /**
     * Soft-deactivates the chunks of every version other than {@code version}: the rows stay in
     * the store (audit trail, "append-only" baseline for experiments) but {@code active} becomes
     * false, so both the vector filter and the keyword query skip them.
     */
    public int deactivateChunksExceptVersion(String documentId, String userId, Integer version) {
        // Spring AI creates vector_store.metadata as json; some installations use jsonb.
        // Cast the merged value back to whatever the column really is.
        String columnType = "jsonb".equalsIgnoreCase(metadataColumnType()) ? "jsonb" : "json";
        return jdbcTemplate.update("""
                        UPDATE vector_store
                        SET metadata = (metadata::jsonb || jsonb_build_object('active', false))::%s
                        WHERE metadata ->> 'documentId' = ?
                          AND metadata ->> 'userId' = ?
                          AND coalesce(metadata ->> 'version', '') <> ?
                          AND coalesce(metadata ->> 'active', 'true') <> 'false'
                        """.formatted(columnType),
                documentId,
                userId,
                String.valueOf(version)
        );
    }

    private String metadataColumnType() {
        List<String> types = jdbcTemplate.queryForList("""
                        SELECT data_type
                        FROM information_schema.columns
                        WHERE table_schema = current_schema()
                          AND table_name = 'vector_store'
                          AND column_name = 'metadata'
                        """,
                String.class
        );
        return types.isEmpty() ? "json" : types.get(0);
    }

    public void ensureSearchableTextColumn() {
        jdbcTemplate.execute("ALTER TABLE vector_store ADD COLUMN IF NOT EXISTS searchable_text tsvector");
        jdbcTemplate.execute("""
                DO $$
                BEGIN
                    IF EXISTS (
                        SELECT 1
                        FROM information_schema.columns
                        WHERE table_schema = current_schema()
                          AND table_name = 'vector_store'
                          AND column_name = 'searchable_text'
                          AND data_type <> 'tsvector'
                    ) THEN
                        ALTER TABLE vector_store
                        ALTER COLUMN searchable_text TYPE tsvector
                        USING to_tsvector('english', coalesce(searchable_text::text, content, ''));
                    END IF;
                END
                $$
                """);
        jdbcTemplate.execute("""
                UPDATE vector_store
                SET searchable_text = to_tsvector(
                    'english',
                    lower(regexp_replace(coalesce(content, ''), '\\s+', ' ', 'g'))
                )
                WHERE searchable_text IS NULL
                """);
        jdbcTemplate.execute("""
                CREATE INDEX IF NOT EXISTS vector_store_searchable_text_idx
                ON vector_store
                USING GIN (searchable_text)
                """);
    }

    /**
     * Keyword search over the caller's active chunks.
     *
     * @param documentId when null or blank the search covers all of the user's active documents
     *                   (corpus-level retrieval); otherwise it is restricted to that document
     */
    public List<Document> keywordSearch(String documentId, String userId, String query, int limit) {
        ensureSearchableTextColumn();
        // OR semantics: plainto_tsquery would AND every word of a natural-language question.
        String tsQuery = TsQueryBuilder.orQuery(normalizeQuery(query));
        if (tsQuery.isBlank()) {
            return Collections.emptyList();
        }

        boolean scopedToDocument = documentId != null && !documentId.isBlank();

        StringBuilder sql = new StringBuilder("""
                SELECT id::text,
                       content,
                       metadata::text,
                       -- ts_rank, length-normalised (flag 1). Measured on BEIR: ts_rank_cd (cover density) with an OR query
                       -- loses ~0.14-0.38 nDCG@10 vs BM25 and made hybrid worse than dense-only; ts_rank closes ~80% of that gap.
                       ts_rank(searchable_text, to_tsquery('english', ?), 1) AS score
                FROM vector_store
                WHERE metadata ->> 'userId' = ?
                  AND metadata ->> 'active' = 'true'
                  AND searchable_text @@ to_tsquery('english', ?)
                """);
        List<Object> args = new ArrayList<>(List.of(tsQuery, userId, tsQuery));

        if (scopedToDocument) {
            sql.append("  AND metadata ->> 'documentId' = ?\n");
            args.add(documentId);
        }
        sql.append("ORDER BY score DESC\nLIMIT ?");
        args.add(limit);

        return jdbcTemplate.query(sql.toString(), documentRowMapper, args.toArray());
    }

    private Map<String, Object> readMetadata(String metadata) {
        if (metadata == null || metadata.isBlank()) {
            return Collections.emptyMap();
        }

        try {
            return objectMapper.readValue(metadata, new TypeReference<>() {
            });
        } catch (Exception ignored) {
            return Collections.emptyMap();
        }
    }

    private String normalizeQuery(String query) {
        if (query == null) {
            return "";
        }

        return WHITESPACE.matcher(query.trim()).replaceAll(" ");
    }

}
