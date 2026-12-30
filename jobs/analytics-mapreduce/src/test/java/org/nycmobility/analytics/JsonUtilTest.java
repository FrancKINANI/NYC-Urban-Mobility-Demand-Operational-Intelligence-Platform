package org.nycmobility.analytics;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;

import org.junit.jupiter.api.Test;

class JsonUtilTest {

    @Test
    void isoFromNaiveMicrosFormatsUtcNaiveTimestampWithoutMicroseconds() {
        long micros = 1_735_718_400_123_456L; // 2025-01-01T08:00:00.123456
        assertEquals("2025-01-01T08:00:00", JsonUtil.isoFromNaiveMicros(micros));
    }

    @Test
    void isoFromNaiveMicrosFloorsPreEpochTimestamps() {
        assertEquals("1969-12-31T23:59:59", JsonUtil.isoFromNaiveMicros(-1L));
        assertEquals("1969-12-31T23:00:00", JsonUtil.isoFromNaiveMicros(-3_600_000_000L));
    }

    @Test
    void floorToHourMicrosFloorsExactlyOnHourBoundary() {
        long hour = 3_600_000_000L;
        assertEquals(0L, JsonUtil.floorToHourMicros(0L));
        assertEquals(0L, JsonUtil.floorToHourMicros(hour - 1L));
        assertEquals(hour, JsonUtil.floorToHourMicros(hour));
        assertEquals(-hour, JsonUtil.floorToHourMicros(-1L));
    }

    @Test
    void floorToDayMicrosFloorsExactlyOnDayBoundary() {
        long day = 86_400_000_000L;
        assertEquals(0L, JsonUtil.floorToDayMicros(0L));
        assertEquals(0L, JsonUtil.floorToDayMicros(day - 1L));
        assertEquals(day, JsonUtil.floorToDayMicros(day));
        assertEquals(-day, JsonUtil.floorToDayMicros(-1L));
    }

    @Test
    void fixed6IsLocaleIndependentAndRoundsToSixDecimals() {
        assertEquals("12.345679", JsonUtil.fixed6(12.3456789));
        assertEquals("0.000000", JsonUtil.fixed6(0.0));
        assertEquals("-2.500000", JsonUtil.fixed6(-2.5));
    }

    @Test
    void quoteEscapesJsonControlAndSpecialCharacters() {
        assertEquals("null", JsonUtil.quote(null));
        assertEquals("\"plain\"", JsonUtil.quote("plain"));
        assertEquals("\"a\\\"b\\\\c\\n\\r\\t\\b\\f\"", JsonUtil.quote("a\"b\\c\n\r\t\b\f"));
        assertEquals("\"\\u0001\"", JsonUtil.quote("\u0001"));
        assertEquals("\"café\"", JsonUtil.quote("café"));
    }

    @Test
    void quoteRoundTripsThroughJsonParser() {
        String original = "run \"quoted\" \\ path\nnext";
        assertEquals(original, parseJsonString(JsonUtil.quote(original)));
    }

    private static String parseJsonString(String quoted) {
        // Vérification minimale sans dépendance JSON : la chaîne doit commencer et finir par des guillemets.
        if (!quoted.startsWith("\"") || !quoted.endsWith("\"")) {
            throw new AssertionError("Chaîne JSON invalide : " + quoted);
        }
        String body = quoted.substring(1, quoted.length() - 1);
        StringBuilder out = new StringBuilder();
        for (int i = 0; i < body.length(); i++) {
            char c = body.charAt(i);
            if (c != '\\') {
                out.append(c);
                continue;
            }
            char esc = body.charAt(++i);
            switch (esc) {
                case '"': out.append('"'); break;
                case '\\': out.append('\\'); break;
                case 'n': out.append('\n'); break;
                case 'r': out.append('\r'); break;
                case 't': out.append('\t'); break;
                case 'b': out.append('\b'); break;
                case 'f': out.append('\f'); break;
                default: throw new AssertionError("Échappement inattendu : " + esc);
            }
        }
        return out.toString();
    }
}
