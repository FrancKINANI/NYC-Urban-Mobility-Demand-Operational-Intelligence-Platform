package org.nycmobility.analytics;

import static org.junit.jupiter.api.Assertions.assertEquals;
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

import org.apache.hadoop.io.LongWritable;
import org.apache.hadoop.mapreduce.Counter;
import org.apache.hadoop.mapreduce.Mapper;
import org.apache.parquet.example.data.simple.SimpleGroup;
import org.apache.parquet.schema.MessageType;
import org.apache.parquet.schema.MessageTypeParser;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

class JobBComponentsTest {

    private static final long DAY_MICROS = 1_735_689_600_000_000L; // 2025-01-01T00:00:00

    private FakeContext context;
    private JobB.OdMapper mapper;

    @BeforeEach
    void setUp() throws Exception {
        context = new FakeContext();
        mapper = new JobB.OdMapper();
    }

    @Test
    void mapperEmitsCountOneOnDayOriginDestinationKey() throws Exception {
        mapper.map(null, row(132, 236, DAY_MICROS + 86_399_999_999L, true), context.asMapperContext());

        assertEquals(1, context.writes.size());
        DayOdKey key = (DayOdKey) context.writes.get(0)[0];
        LongWritable value = (LongWritable) context.writes.get(0)[1];
        assertEquals(DAY_MICROS, key.getDayStartMicros());
        assertEquals(132, key.getPickupLocationId());
        assertEquals(236, key.getDropoffLocationId());
        assertEquals(1L, value.get());
        assertEquals(1, context.counter("ROWS_READ"));
        assertEquals(1, context.counter("ROWS_EMITTED"));
    }

    @Test
    void mapperRejectsInvalidRowBeforeEmitting() {
        IOException error = assertThrows(IOException.class, () ->
                mapper.map(null, row(132, 236, DAY_MICROS, false), context.asMapperContext()));
        assertTrue(error.getMessage().contains("is_valid=false"));
        assertEquals(1, context.counter("INVALID_ROWS_IN_CLEAN"));
        assertEquals(0, context.counter("ROWS_EMITTED"));
        assertTrue(context.writes.isEmpty());
    }

    @Test
    void mapperRejectsMissingDropoffLocation() {
        MessageType schema = MessageTypeParser.parseMessageType(JobB.PROJECTION);
        SimpleGroup row = new SimpleGroup(schema);
        row.add("pickup_datetime", DAY_MICROS);
        row.add("pickup_location_id", 132);
        row.add("is_valid", true);
        IOException error = assertThrows(IOException.class, () ->
                mapper.map(null, row, context.asMapperContext()));
        assertTrue(error.getMessage().contains("dropoff_location_id NULL"));
        assertEquals(1, context.counter("MALFORMED_ROWS"));
    }

    @Test
    void mapperRejectsOutOfRangeOriginAndDestination() throws Exception {
        assertThrows(IOException.class, () ->
                mapper.map(null, row(0, 236, DAY_MICROS, true), context.asMapperContext()));
        assertEquals(1, context.counter("MALFORMED_ROWS"));

        context = new FakeContext();
        mapper = new JobB.OdMapper();
        assertThrows(IOException.class, () ->
                mapper.map(null, row(132, 266, DAY_MICROS, true), context.asMapperContext()));
        assertEquals(1, context.counter("MALFORMED_ROWS"));
    }

    @Test
    void combinerSumsCountsForSameKey() throws Exception {
        JobB.OdCombiner combiner = new JobB.OdCombiner();
        combiner.reduce(new DayOdKey(), Arrays.asList(new LongWritable(2), new LongWritable(5)),
                context.asRawContext());
        assertEquals(1, context.writes.size());
        assertEquals(7L, ((LongWritable) context.writes.get(0)[1]).get());
    }

    @Test
    void odJsonMatchesContract() {
        DayOdKey key = new DayOdKey();
        key.set(DAY_MICROS, 132, 236);
        assertEquals(
                "{\"dataset_version\":\"yellow_2025_v001\",\"run_id\":\"r1\","
                        + "\"period_start\":\"2025-01-01T00:00:00\",\"period_grain\":\"day\","
                        + "\"timezone\":\"America/New_York\",\"pickup_location_id\":132,"
                        + "\"dropoff_location_id\":236,\"trip_count\":7}",
                JobB.OdReducer.odJson("r1", "yellow_2025_v001", key, 7L));
    }

    private static SimpleGroup row(int origin, int destination, long pickupMicros, boolean valid) {
        MessageType schema = MessageTypeParser.parseMessageType(JobB.PROJECTION);
        SimpleGroup row = new SimpleGroup(schema);
        row.add("pickup_datetime", pickupMicros);
        row.add("pickup_location_id", origin);
        row.add("dropoff_location_id", destination);
        row.add("is_valid", valid);
        return row;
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

        Mapper<Void, org.apache.parquet.example.data.Group, DayOdKey, LongWritable>.Context asMapperContext() {
            return raw;
        }

        @SuppressWarnings("rawtypes")
        org.apache.hadoop.mapreduce.Reducer.Context asRawContext() {
            return reducerRaw;
        }

        long counter(String name) {
            AtomicLong value = counters.get(JobB.GROUP + ":" + name);
            return value == null ? 0L : value.get();
        }
    }
}
