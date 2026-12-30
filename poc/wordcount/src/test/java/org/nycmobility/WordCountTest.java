package org.nycmobility;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.doAnswer;
import static org.mockito.Mockito.mock;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

import org.apache.hadoop.io.LongWritable;
import org.apache.hadoop.io.Text;
import org.apache.hadoop.mapreduce.Mapper;
import org.apache.hadoop.mapreduce.Reducer;
import org.junit.jupiter.api.Test;

class WordCountTest {

    @Test
    @SuppressWarnings("unchecked")
    void tokenizerMapperEmitsOneForEachWhitespaceSeparatedToken() throws Exception {
        Mapper.Context raw = mock(Mapper.Context.class);
        List<String> words = new ArrayList<>();
        List<Long> counts = new ArrayList<>();
        doAnswer(invocation -> {
            words.add(invocation.getArgument(0).toString());
            counts.add(((LongWritable) invocation.getArgument(1)).get());
            return null;
        }).when(raw).write(any(), any());

        WordCount.TokenizerMapper mapper = new WordCount.TokenizerMapper();
        mapper.map(new Object(), new Text("  yellow   taxi\nyellow\t"), raw);

        assertEquals(Arrays.asList("yellow", "taxi", "yellow"), words);
        assertEquals(Arrays.asList(1L, 1L, 1L), counts);
    }

    @Test
    @SuppressWarnings("unchecked")
    void sumReducerAccumulatesValuesBeyondIntRange() throws Exception {
        Reducer.Context raw = mock(Reducer.Context.class);
        List<Object> keys = new ArrayList<>();
        List<Long> totals = new ArrayList<>();
        doAnswer(invocation -> {
            keys.add(invocation.getArgument(0));
            totals.add(((LongWritable) invocation.getArgument(1)).get());
            return null;
        }).when(raw).write(any(), any());

        WordCount.IntSumReducer reducer = new WordCount.IntSumReducer();
        reducer.reduce(new Text("yellow"), Arrays.asList(
                new LongWritable(3_000_000_000L),
                new LongWritable(3_000_000_000L),
                new LongWritable(7L)), raw);

        assertEquals(1, keys.size());
        assertEquals("yellow", keys.get(0).toString());
        assertEquals(6_000_000_007L, totals.get(0));
    }
}
