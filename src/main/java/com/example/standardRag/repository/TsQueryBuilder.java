package com.example.standardRag.repository;

import java.util.LinkedHashSet;
import java.util.Locale;
import java.util.Set;
import java.util.regex.Pattern;

/**
 * Builds a PostgreSQL {@code to_tsquery} string with OR semantics from free text.
 *
 * <p>{@code plainto_tsquery} ANDs every term, so a natural-language question such as
 * "what is the dependency injection scope of a bean" only matches chunks that contain
 * <em>all</em> of its words. That makes the sparse (keyword) retriever almost always return
 * nothing and understates the benefit of hybrid search. OR semantics match what BM25-style
 * retrievers do. Stop words are removed by the {@code english} text-search configuration
 * when the query is parsed by PostgreSQL.
 *
 * <p>Only letters and digits survive tokenisation, so the output can never contain tsquery
 * operators ({@code & | ! ( ) : * <->}) and is safe to pass as a bind parameter.
 */
public final class TsQueryBuilder {

    /** Upper bound on distinct terms, to keep very long pasted queries cheap. */
    public static final int MAX_TERMS = 32;

    private static final Pattern NON_WORD = Pattern.compile("[^\\p{L}\\p{N}]+");

    private TsQueryBuilder() {
    }

    /**
     * @return terms joined by {@code " | "}, or an empty string when the input has no usable term
     */
    public static String orQuery(String text) {
        if (text == null || text.isBlank()) {
            return "";
        }

        Set<String> terms = new LinkedHashSet<>();
        for (String token : NON_WORD.split(text.toLowerCase(Locale.ROOT))) {
            if (!token.isEmpty()) {
                terms.add(token);
                if (terms.size() == MAX_TERMS) {
                    break;
                }
            }
        }
        return String.join(" | ", terms);
    }
}
