package org.nycmobility.analytics;

import java.time.Instant;
import java.time.LocalDateTime;
import java.time.ZoneOffset;
import java.time.format.DateTimeFormatter;
import java.util.Locale;

/** Formatage déterministe (ISO naïf, flottants à précision fixe, échappement JSON). */
final class JsonUtil {
    static final String TIMEZONE = "America/New_York";
    private static final DateTimeFormatter ISO_SECONDS =
            DateTimeFormatter.ofPattern("yyyy-MM-dd'T'HH:mm:ss", Locale.ROOT);
    private static final long MICROS_PER_SECOND = 1_000_000L;

    private JsonUtil() {}

    /** Convertit des microsecondes naïves (heure murale locale) en ISO sans offset. */
    static String isoFromNaiveMicros(long micros) {
        long seconds = Math.floorDiv(micros, MICROS_PER_SECOND);
        int microOfSecond = (int) Math.floorMod(micros, MICROS_PER_SECOND);
        LocalDateTime ts = LocalDateTime.ofEpochSecond(seconds, microOfSecond * 1_000, ZoneOffset.UTC);
        return ISO_SECONDS.format(ts);
    }

    static String fixed6(double value) {
        return String.format(Locale.ROOT, "%.6f", value);
    }

    static String quote(String value) {
        if (value == null) {
            return "null";
        }
        StringBuilder out = new StringBuilder(value.length() + 2);
        out.append('"');
        for (int i = 0; i < value.length(); i++) {
            char c = value.charAt(i);
            switch (c) {
                case '"':
                    out.append("\\\"");
                    break;
                case '\\':
                    out.append("\\\\");
                    break;
                case '\b':
                    out.append("\\b");
                    break;
                case '\f':
                    out.append("\\f");
                    break;
                case '\n':
                    out.append("\\n");
                    break;
                case '\r':
                    out.append("\\r");
                    break;
                case '\t':
                    out.append("\\t");
                    break;
                default:
                    if (c < 0x20) {
                        out.append(String.format(Locale.ROOT, "\\u%04x", (int) c));
                    } else {
                        out.append(c);
                    }
            }
        }
        out.append('"');
        return out.toString();
    }

    static long floorToHourMicros(long pickupMicros) {
        return Math.floorDiv(pickupMicros, 3_600_000_000L) * 3_600_000_000L;
    }

    static long floorToDayMicros(long pickupMicros) {
        return Math.floorDiv(pickupMicros, 86_400_000_000L) * 86_400_000_000L;
    }
}
