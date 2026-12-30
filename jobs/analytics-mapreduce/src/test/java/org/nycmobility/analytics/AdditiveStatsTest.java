package org.nycmobility.analytics;

import static org.junit.jupiter.api.Assertions.assertEquals;

import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.DataInputStream;
import java.io.DataOutputStream;
import java.io.IOException;

import org.junit.jupiter.api.Test;

class AdditiveStatsTest {

    @Test
    void addAccumulatesEveryAdditiveFieldWithoutAveraging() {
        AdditiveStats total = stats(1, 10.5, 2.25, 1, 12.5, 0);
        total.add(stats(2, 20.0, 4.5, 0, 0.0, 1));
        total.add(stats(1, 0.0, 0.0, 0, 0.0, 0));
        assertEquals(4, total.getTripCount());
        assertEquals(30.5, total.getSumDurationMin());
        assertEquals(6.75, total.getSumDistanceMi(), 1e-12);
        assertEquals(1, total.getSpeedValidCount());
        assertEquals(12.5, total.getSumSpeedMph());
        assertEquals(1, total.getFlaggedCount());
    }

    @Test
    void writableSerializationRoundTripsAllFields() throws IOException {
        AdditiveStats original = stats(17, 123.5, 45.75, 9, 321.25, 3);
        ByteArrayOutputStream bytes = new ByteArrayOutputStream();
        original.write(new DataOutputStream(bytes));
        AdditiveStats decoded = new AdditiveStats();
        decoded.readFields(new DataInputStream(new ByteArrayInputStream(bytes.toByteArray())));
        assertEquals(original.getTripCount(), decoded.getTripCount());
        assertEquals(original.getSumDurationMin(), decoded.getSumDurationMin());
        assertEquals(original.getSumDistanceMi(), decoded.getSumDistanceMi());
        assertEquals(original.getSpeedValidCount(), decoded.getSpeedValidCount());
        assertEquals(original.getSumSpeedMph(), decoded.getSumSpeedMph());
        assertEquals(original.getFlaggedCount(), decoded.getFlaggedCount());
    }

    @Test
    void defaultInstanceIsZeroed() {
        AdditiveStats empty = new AdditiveStats();
        assertEquals(0, empty.getTripCount());
        assertEquals(0.0, empty.getSumDurationMin());
        assertEquals(0.0, empty.getSumDistanceMi());
        assertEquals(0, empty.getSpeedValidCount());
        assertEquals(0.0, empty.getSumSpeedMph());
        assertEquals(0, empty.getFlaggedCount());
    }

    private static AdditiveStats stats(
            long tripCount, double duration, double distance, long speedValid,
            double speedSum, long flagged) {
        AdditiveStats stats = new AdditiveStats();
        stats.set(tripCount, duration, distance, speedValid, speedSum, flagged);
        return stats;
    }
}
