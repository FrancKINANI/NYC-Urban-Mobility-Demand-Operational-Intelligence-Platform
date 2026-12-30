package org.nycmobility.analytics;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNotEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.DataInputStream;
import java.io.DataOutputStream;
import java.io.IOException;

import org.junit.jupiter.api.Test;

class WritableKeysTest {

    @Test
    void hourZoneKeySerializationRoundTrips() throws IOException {
        HourZoneKey original = new HourZoneKey();
        original.set(1_735_718_400_000_000L, 161);
        HourZoneKey decoded = new HourZoneKey();
        decoded.readFields(dataInput(serialize(original)));
        assertEquals(original, decoded);
        assertEquals(original.hashCode(), decoded.hashCode());
        assertEquals(1_735_718_400_000_000L, decoded.getHourStartMicros());
        assertEquals(161, decoded.getPickupLocationId());
    }

    @Test
    void hourZoneKeyCompareToOrdersByHourThenLocation() {
        HourZoneKey reference = key(100L, 161);
        assertEquals(0, reference.compareTo(key(100L, 161)));
        assertTrue(reference.compareTo(key(101L, 1)) < 0);
        assertTrue(reference.compareTo(key(99L, 265)) > 0);
        assertTrue(reference.compareTo(key(100L, 160)) > 0);
        assertTrue(reference.compareTo(key(100L, 162)) < 0);
    }

    @Test
    void hourZoneKeyEqualityAndHashCodeFollowLogicalFields() {
        HourZoneKey first = key(100L, 161);
        assertEquals(first, first);
        assertEquals(first, key(100L, 161));
        assertNotEquals(first, key(100L, 162));
        assertNotEquals(first, key(101L, 161));
        assertNotEquals(first, null);
        assertNotEquals(first, "100|161");
        assertEquals(0, first.compareTo(key(100L, 161)));
    }

    @Test
    void hourZoneKeyToStringUsesIsoNaiveHourAndLocation() {
        assertEquals("2025-01-01T08:00:00|161", key(1_735_718_400_000_000L, 161).toString());
    }

    @Test
    void dayOdKeySerializationRoundTrips() throws IOException {
        DayOdKey original = new DayOdKey();
        original.set(1_735_689_600_000_000L, 132, 236);
        DayOdKey decoded = new DayOdKey();
        decoded.readFields(dataInput(serialize(original)));
        assertEquals(original, decoded);
        assertEquals(original.hashCode(), decoded.hashCode());
        assertEquals(1_735_689_600_000_000L, decoded.getDayStartMicros());
        assertEquals(132, decoded.getPickupLocationId());
        assertEquals(236, decoded.getDropoffLocationId());
    }

    @Test
    void dayOdKeyCompareToOrdersByDayThenOriginThenDestination() {
        DayOdKey reference = odKey(100L, 132, 236);
        assertEquals(0, reference.compareTo(odKey(100L, 132, 236)));
        assertTrue(reference.compareTo(odKey(101L, 1, 1)) < 0);
        assertTrue(reference.compareTo(odKey(99L, 265, 265)) > 0);
        assertTrue(reference.compareTo(odKey(100L, 131, 265)) > 0);
        assertTrue(reference.compareTo(odKey(100L, 133, 1)) < 0);
        assertTrue(reference.compareTo(odKey(100L, 132, 235)) > 0);
        assertTrue(reference.compareTo(odKey(100L, 132, 237)) < 0);
    }

    @Test
    void dayOdKeyEqualityAndHashCodeFollowAllLogicalFields() {
        DayOdKey first = odKey(100L, 132, 236);
        assertEquals(first, first);
        assertEquals(first, odKey(100L, 132, 236));
        assertNotEquals(first, odKey(101L, 132, 236));
        assertNotEquals(first, odKey(100L, 133, 236));
        assertNotEquals(first, odKey(100L, 132, 237));
        assertNotEquals(first, null);
        assertNotEquals(first, "2025-01-01T00:00:00|132|236");
        assertFalse(first.equals(odKey(100L, 132, 237)));
    }

    @Test
    void dayOdKeyToStringUsesIsoNaiveDay() {
        DayOdKey key = odKey(1_735_689_600_000_000L, 132, 236);
        assertEquals("2025-01-01T00:00:00|132|236", key.toString());
    }

    private static HourZoneKey key(long micros, int location) {
        HourZoneKey key = new HourZoneKey();
        key.set(micros, location);
        return key;
    }

    private static DayOdKey odKey(long micros, int origin, int destination) {
        DayOdKey key = new DayOdKey();
        key.set(micros, origin, destination);
        return key;
    }

    private static byte[] serialize(HourZoneKey key) throws IOException {
        ByteArrayOutputStream bytes = new ByteArrayOutputStream();
        key.write(new DataOutputStream(bytes));
        return bytes.toByteArray();
    }

    private static byte[] serialize(DayOdKey key) throws IOException {
        ByteArrayOutputStream bytes = new ByteArrayOutputStream();
        key.write(new DataOutputStream(bytes));
        return bytes.toByteArray();
    }

    private static DataInputStream dataInput(byte[] bytes) {
        return new DataInputStream(new ByteArrayInputStream(bytes));
    }
}
