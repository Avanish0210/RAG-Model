package com.example.standardRag.repository;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

class TsQueryBuilderTest {

    @Test
    void joinsTermsWithOr() {
        assertEquals("what | is | dependency | injection",
                TsQueryBuilder.orQuery("What is dependency injection?"));
    }

    @Test
    void removesDuplicatesAndKeepsOrder() {
        assertEquals("spring | boot", TsQueryBuilder.orQuery("Spring boot SPRING"));
    }

    @Test
    void blankOrNullGivesEmpty() {
        assertEquals("", TsQueryBuilder.orQuery(null));
        assertEquals("", TsQueryBuilder.orQuery("   "));
        assertEquals("", TsQueryBuilder.orQuery("?!.,;"));
    }

    @Test
    void neverEmitsTsqueryOperators() {
        String q = TsQueryBuilder.orQuery("a&b | !c (d) e:* f<->g 'h' \\ ");
        assertFalse(q.matches(".*[&!():*<>'\\\\].*"), q);
        assertEquals("a | b | c | d | e | f | g | h", q);
    }

    @Test
    void keepsIdentifiersAndUnicodeLetters() {
        assertEquals("emp | 4821 | zürich", TsQueryBuilder.orQuery("EMP-4821 Zürich"));
    }

    @Test
    void capsNumberOfTerms() {
        StringBuilder sb = new StringBuilder();
        for (int i = 0; i < 100; i++) {
            sb.append("term").append(i).append(' ');
        }
        String q = TsQueryBuilder.orQuery(sb.toString());
        assertEquals(TsQueryBuilder.MAX_TERMS, q.split(" \\| ").length);
        assertTrue(q.startsWith("term0 | term1"));
    }
}
