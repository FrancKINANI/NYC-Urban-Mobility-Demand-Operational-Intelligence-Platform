package org.nycmobility.analytics;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.anyLong;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.Mockito.doAnswer;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

import java.io.IOException;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.concurrent.atomic.AtomicLong;

import org.apache.hadoop.io.NullWritable;
import org.apache.hadoop.mapreduce.Counter;
import org.apache.hadoop.mapreduce.Mapper;
import org.apache.parquet.example.data.Group;
import org.apache.parquet.example.data.simple.SimpleGroup;
import org.apache.parquet.schema.MessageType;
import org.apache.parquet.schema.MessageTypeParser;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

class JobAComponentsTest {

    private static final long HOUR_MICROS = 1_735_718_400_000_000L; // 2025-01-01T08:00:00
    private static final byte[] SINGLE = new byte[0];

    private FakeContext context;
    private JobA.StatsMapper mapper;

    @BeforeEach
    void setUp() throws Exception {
        context = new FakeContext();
        mapper = new JobA.StatsMapper();
    }

    @Test
    void mapperEmitsAdditiveStatsAndFloorsTimestampToHour() throws Exception {
        mapper.map(null, row(161, HOUR_MICROS + 1_234_567L, 10.0, 2.0, 12.0, "ZERO_DISTANCE", true), context.asMapperContext());

        assertEquals(1, context.writes.size());
        HourZoneKey key = (HourZoneKey) context.writes.get(0)[0];
        AdditiveStats stats = (AdditiveStats) context.writes.get(0)[1];
        assertEquals(HOUR_MICROS, key.getHourStartMicros());
        assertEquals(161, key.getPickupLocationId());
        assertEquals(1, stats.getTripCount());
        assertEquals(10.0, stats.getSumDurationMin());
        assertEquals(2.0, stats.getSumDistanceMi());
        assertEquals(1, stats.getSpeedValidCount());
        assertEquals(12.0, stats.getSumSpeedMph());
        assertEquals(1, stats.getFlaggedCount());
        assertEquals(1, context.counter("ROWS_READ"));
        assertEquals(1, context.counter("ROWS_EMITTED"));
        assertEquals(1, context.counter("SPEED_VALID_ROWS"));
        assertEquals(1, context.counter("FLAGGED_ROWS"));
    }

    @Test
    void mapperTreatsMissingSpeedAsInvalidSpeedWithoutFailing() throws Exception {
        mapper.map(null, row(161, HOUR_MICROS, 10.0, 2.0, null, null, true), context.asMapperContext());

        AdditiveStats stats = (AdditiveStats) context.writes.get(0)[1];
        assertEquals(1, stats.getTripCount());
        assertEquals(0, stats.getSpeedValidCount());
        assertEquals(0.0, stats.getSumSpeedMph());
        assertEquals(0, stats.getFlaggedCount());
        assertEquals(0, context.counter("SPEED_VALID_ROWS"));
    }

    @Test
    void mapperExcludesSpeedWhenDurationOrDistanceIsZero() throws Exception {
        mapper.map(null, row(161, HOUR_MICROS, 0.0, 2.0, 15.0, null, true), context.asMapperContext());

        AdditiveStats stats = (AdditiveStats) context.writes.get(0)[1];
        assertEquals(0, stats.getSpeedValidCount());
        assertEquals(0.0, stats.getSumSpeedMph());
        assertEquals(0, context.counter("SPEED_VALID_ROWS"));
    }

    @Test
    void mapperRejectsInvalidRowAndIncrementsProjectionCounter() {
        IOException error = assertThrows(IOException.class, () ->
                mapper.map(null, row(161, HOUR_MICROS, 10.0, 2.0, 12.0, null, false), context.asMapperContext()));
        assertTrue(error.getMessage().contains("is_valid=false"));
        assertEquals(1, context.counter("ROWS_READ"));
        assertEquals(1, context.counter("INVALID_ROWS_IN_CLEAN"));
        assertEquals(0, context.counter("ROWS_EMITTED"));
        assertTrue(context.writes.isEmpty());
    }

    @Test
    void mapperRejectsLocationOutsideSupportedRange() {
        IOException error = assertThrows(IOException.class, () ->
                mapper.map(null, row(266, HOUR_MICROS, 10.0, 2.0, 12.0, null, true), context.asMapperContext()));
        assertTrue(error.getMessage().contains("pickup_location_id"));
        assertEquals(1, context.counter("MALFORMED_ROWS"));
        assertTrue(context.writes.isEmpty());
    }

    @Test
    void mapperRejectsMissingPickupDatetime() {
        SimpleGroup row = row(161, HOUR_MICROS, 10.0, 2.0, 12.0, null, true);
        // Construit une ligne sans pickup_datetime pour tester le contrôle NULL.
        SimpleGroup missing = new SimpleGroup(row.getType());
        missing.add("pickup_location_id", 161);
        missing.add("duration_minutes", 10.0);
        missing.add("trip_distance_mi", 2.0);
        missing.addGroup("quality_flags");
        missing.add("is_valid", true);
        IOException error = assertThrows(IOException.class, () ->
                mapper.map(null, missing, context.asMapperContext()));
        assertTrue(error.getMessage().contains("pickup_datetime NULL"));
        assertEquals(1, context.counter("MALFORMED_ROWS"));
    }

    @Test
    void mapperRejectsNegativeDurationAndNonFiniteDistance() throws Exception {
        assertThrows(IOException.class, () ->
                mapper.map(null, row(161, HOUR_MICROS, -1.0, 2.0, 12.0, null, true), context.asMapperContext()));
        context = new FakeContext();
        assertThrows(IOException.class, () ->
                mapper.map(null, row(161, HOUR_MICROS, 10.0, Double.NaN, 12.0, null, true), context.asMapperContext()));
        assertEquals(1, context.counter("MALFORMED_ROWS"));
    }

    @Test
    void combinerSumsValuesInsteadOfAveragingThem() throws Exception {
        JobA.StatsCombiner combiner = new JobA.StatsCombiner();
        AdditiveStats first = stats(1, 10.0, 2.0, 1, 12.0, 0);
        AdditiveStats second = stats(3, 30.0, 6.0, 1, 8.0, 1);
        combiner.reduce(new HourZoneKey(), Arrays.asList(first, second), context.asRawContext());
        assertEquals(1, context.writes.size());
        AdditiveStats total = (AdditiveStats) context.writes.get(0)[1];
        assertEquals(4, total.getTripCount());
        assertEquals(40.0, total.getSumDurationMin());
        assertEquals(8.0, total.getSumDistanceMi());
        assertEquals(2, total.getSpeedValidCount());
        assertEquals(20.0, total.getSumSpeedMph());
        assertEquals(1, total.getFlaggedCount());
    }

    @Test
    void demandJsonMatchesContract() {
        HourZoneKey key = new HourZoneKey();
        key.set(HOUR_MICROS, 161);
        assertEquals(
                "{\"dataset_version\":\"yellow_2025_v001\",\"run_id\":\"r1\","
                        + "\"hour_start\":\"2025-01-01T08:00:00\","
                        + "\"timezone\":\"America/New_York\",\"pickup_location_id\":161,"
                        + "\"pickup_count\":4}",
                JobA.StatsReducer.demandJson("r1", "yellow_2025_v001", key, stats(4, 40.0, 10.0, 2, 24.0, 1)));
    }

    @Test
    void performanceJsonComputesMeansFromSumsAndKeepsMedianNull() {
        HourZoneKey key = new HourZoneKey();
        key.set(HOUR_MICROS, 161);
        String json = JobA.StatsReducer.performanceJson(
                "r1", "yellow_2025_v001", key, stats(4, 40.0, 10.0, 2, 24.0, 1));
        assertEquals(
                "{\"dataset_version\":\"yellow_2025_v001\",\"run_id\":\"r1\","
                        + "\"hour_start\":\"2025-01-01T08:00:00\","
                        + "\"timezone\":\"America/New_York\",\"pickup_location_id\":161,"
                        + "\"trip_count\":4,\"sum_duration_min\":40.000000,"
                        + "\"mean_duration_min\":10.000000,\"median_duration_min\":null,"
                        + "\"sum_distance_mi\":10.000000,\"mean_distance_mi\":2.500000,"
                        + "\"speed_valid_count\":2,\"sum_speed_mph\":24.000000,"
                        + "\"mean_speed_mph\":12.000000,\"flagged_count\":1}",
                json);
    }

    @Test
    void performanceJsonUsesNullMeanSpeedWhenNoValidSpeed() {
        HourZoneKey key = new HourZoneKey();
        key.set(HOUR_MICROS, 161);
        String json = JobA.StatsReducer.performanceJson(
                "r1", "yellow_2025_v001", key, stats(2, 20.0, 4.0, 0, 0.0, 0));
        assertTrue(json.contains("\"speed_valid_count\":0"));
        assertTrue(json.contains("\"mean_speed_mph\":null"));
        assertFalse(json.contains("\"mean_speed_mph\":0"));
    }

    private static SimpleGroup row(
            int pickupLocationId, long pickupMicros, double duration, double distance,
            Double speed, String flag, boolean valid) {
        MessageType schema = MessageTypeParser.parseMessageType(JobA.PROJECTION);
        SimpleGroup row = new SimpleGroup(schema);
        row.add("pickup_datetime", pickupMicros);
        row.add("pickup_location_id", pickupLocationId);
        row.add("duration_minutes", duration);
        row.add("trip_distance_mi", distance);
        if (speed != null) {
            row.add("estimated_speed_mph", speed);
        }
        Group flagsGroup = row.addGroup("quality_flags");
        if (flag != null) {
            flagsGroup.addGroup("list").add("element", flag);
        }
        row.add("is_valid", valid);
        return row;
    }

    private static AdditiveStats stats(
            long tripCount, double duration, double distance, long speedValid,
            double speedSum, long flagged) {
        AdditiveStats stats = new AdditiveStats();
        stats.set(tripCount, duration, distance, speedValid, speedSum, flagged);
        return stats;
    }

    @SuppressWarnings({"rawtypes", "unchecked"})
    static final class FakeContext {
        final Mapper.Context raw = mock(Mapper.Context.class);
        final org.apache.hadoop.mapreduce.Reducer.Context reducerRaw =
                mock(org.apache.hadoop.mapreduce.Reducer.Context.class);
        final List<Object[]> writes = new ArrayList<>();
        private final Map<String, AtomicLong> counters = new HashMap<>();

        FakeContext() throws IOException, InterruptedException {
            when(raw.getCounter(anyString(), anyString())).thenAnswer(this::counterFor);
            when(reducerRaw.getCounter(anyString(), anyString())).thenAnswer(this::counterFor);
            doAnswer(invocation -> {
                writes.add(new Object[]{invocation.getArgument(0), invocation.getArgument(1)});
                return null;
            }).when(raw).write(any(), any());
            doAnswer(invocation -> {
                writes.add(new Object[]{invocation.getArgument(0), invocation.getArgument(1)});
                return null;
            }).when(reducerRaw).write(any(), any());
        }

        private Counter counterFor(org.mockito.invocation.InvocationOnMock invocation) {
            String key = invocation.getArgument(0) + ":" + invocation.getArgument(1);
            AtomicLong value = counters.computeIfAbsent(key, ignored -> new AtomicLong());
            Counter counter = mock(Counter.class);
            doAnswer(increment -> {
                value.addAndGet(((Number) increment.getArgument(0)).longValue());
                return null;
            }).when(counter).increment(anyLong());
            return counter;
        }

        Mapper<Void, Group, HourZoneKey, AdditiveStats>.Context asMapperContext() {
            return raw;
        }

        @SuppressWarnings("rawtypes")
        org.apache.hadoop.mapreduce.Reducer.Context asRawContext() {
            return reducerRaw;
        }

        long counter(String name) {
            AtomicLong value = counters.get(JobA.GROUP + ":" + name);
            return value == null ? 0L : value.get();
        }
    }
}
