package com.example.standardRag.service;

import com.example.standardRag.repository.DocumentRepository;
import com.example.standardRag.security.AuthUtil;
import lombok.RequiredArgsConstructor;
import org.springframework.ai.document.Document;
import org.springframework.stereotype.Service;

import java.util.List;

@Service
@RequiredArgsConstructor
public class RetrievalService {
    private static final int DEFAULT_TOP_K = 8;

    private final DocumentRepository documentRepository;
    private final HybridSearchService hybridSearchService;
    private final AuthUtil authUtil;

    /**
     * @param documentId optional. When given, ownership is verified and the search is restricted
     *                   to that document; when null or blank the search covers all of the
     *                   caller's active documents. Tenant isolation does not depend on this
     *                   argument: the userId filter is always applied inside the search.
     */
    public List<Document> retrieve(String documentId, String query) {
        String userId = authUtil.getCurrentUserId().toString();

        if (documentId == null || documentId.isBlank()) {
            return hybridSearchService.search(null, userId, query, DEFAULT_TOP_K);
        }

        documentRepository.findByDocumentIdAndUserIdAndActiveTrue(documentId, userId)
                .orElseThrow(() -> new RuntimeException("Document not found"));

        return hybridSearchService.search(documentId, userId, query, DEFAULT_TOP_K);
    }
}
