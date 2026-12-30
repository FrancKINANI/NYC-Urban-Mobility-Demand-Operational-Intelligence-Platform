package org.nycmobility.analytics;

import java.io.IOException;

import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.util.Tool;
import org.apache.hadoop.fs.Path;
import org.apache.hadoop.io.LongWritable;
import org.apache.hadoop.io.NullWritable;
import org.apache.hadoop.io.Text;
import org.apache.hadoop.mapreduce.Job;
import org.apache.hadoop.mapreduce.Mapper;
import org.apache.hadoop.mapreduce.Reducer;
import org.apache.hadoop.mapreduce.lib.input.FileInputFormat;
import org.apache.hadoop.mapreduce.lib.output.FileOutputFormat;
import org.apache.hadoop.mapreduce.lib.output.MultipleOutputs;
import org.apache.hadoop.mapreduce.lib.output.TextOutputFormat;
import org.apache.hadoop.util.ToolRunner;
import org.apache.parquet.example.data.Group;
import org.apache.parquet.example.data.simple.SimpleGroup;
import org.apache.parquet.hadoop.ParquetInputFormat;
import org.apache.parquet.hadoop.api.ReadSupport;
import org.apache.parquet.hadoop.example.GroupReadSupport;
import org.apache.parquet.schema.GroupType;
import org.apache.parquet.schema.PrimitiveType.PrimitiveTypeName;

/**
 * Job B — Flux origine-destination, grain day (D-07).
 *
 * Lit directement clean/ avec projection de 4 colonnes (pickup_datetime,
 * pickup_location_id, dropoff_location_id, is_valid). Mapper émet 1 par trajet
 * valide sur la clé (day_start, origin, dest) ; reducer somme trip_count et écrit
 * un document JSONL od_flows par clé. Aucun filtrage métier supplémentaire.
 */
public class JobB implements Tool {
    private Configuration conf;

    @Override
    public void setConf(Configuration conf) { this.conf = conf; }

    @Override
    public Configuration getConf() { return conf; }

    static final String GROUP = "NYC_MOBILITY";
    static final String CFG_RUN_ID = "nyc.run.id";
    static final String CFG_DATASET_VERSION = "nyc.dataset.version";
    static final String PROJ_INVALID = "INVALID_ROWS_IN_CLEAN";
    static final String PROJ_MALFORMED = "MALFORMED_ROWS";
    static final String PERIOD_GRAIN = "day";
    static final String OUT_OD = "od";
    static final String OD_BASE = "od_flows/part";

    static final String PROJECTION =
            "message clean_job_b_projection {\n"
            + "  optional int64 pickup_datetime;\n"
            + "  optional int32 pickup_location_id;\n"
            + "  optional int32 dropoff_location_id;\n"
            + "  required boolean is_valid;\n"
            + "}";

    public static class OdMapper extends Mapper<Void, Group, DayOdKey, LongWritable> {
        private int pickupIdx = -1;
        private int pickupLocationIdx = -1;
        private int dropoffLocationIdx = -1;
        private int validIdx = -1;
        private boolean resolved;
        private final DayOdKey outKey = new DayOdKey();
        private final LongWritable one = new LongWritable(1L);

        private void resolveIndexes(GroupType schema) throws IOException {
            try {
                pickupIdx = schema.getFieldIndex("pickup_datetime");
                pickupLocationIdx = schema.getFieldIndex("pickup_location_id");
                dropoffLocationIdx = schema.getFieldIndex("dropoff_location_id");
                validIdx = schema.getFieldIndex("is_valid");
                checkPrimitive(schema, pickupIdx, "pickup_datetime", PrimitiveTypeName.INT64);
                checkPrimitive(schema, pickupLocationIdx, "pickup_location_id", PrimitiveTypeName.INT32);
                checkPrimitive(schema, dropoffLocationIdx, "dropoff_location_id", PrimitiveTypeName.INT32);
                checkPrimitive(schema, validIdx, "is_valid", PrimitiveTypeName.BOOLEAN);
                resolved = true;
            } catch (RuntimeException exc) {
                throw new IOException("Schéma clean/ incompatible pour Job B : " + exc.getMessage(), exc);
            }
        }

        private static void checkPrimitive(GroupType schema, int idx, String name, PrimitiveTypeName expected)
                throws IOException {
            if (!schema.getType(idx).isPrimitive()) {
                throw new IOException("Champ " + name + " non primitif");
            }
            PrimitiveTypeName actual = schema.getType(idx).asPrimitiveType().getPrimitiveTypeName();
            if (actual != expected) {
                throw new IOException("Type Parquet inattendu pour " + name + " : " + actual + " != " + expected);
            }
        }

        private void malformed(Context context, String message) throws IOException {
            context.getCounter(GROUP, PROJ_MALFORMED).increment(1);
            throw new IOException("Ligne clean/ non conforme (Job B) : " + message);
        }

        @Override
        protected void map(Void ignored, Group row, Context context)
                throws IOException, InterruptedException {
            if (!resolved) {
                if (!(row instanceof SimpleGroup)) {
                    throw new IOException("Groupe Parquet inattendu : " + row.getClass().getName());
                }
                resolveIndexes(((SimpleGroup) row).getType());
            }
            context.getCounter(GROUP, "ROWS_READ").increment(1);

            if (row.getFieldRepetitionCount(validIdx) == 0 || !row.getBoolean(validIdx, 0)) {
                context.getCounter(GROUP, PROJ_INVALID).increment(1);
                throw new IOException("Ligne invalide rencontrée dans clean/ (is_valid=false)");
            }
            if (row.getFieldRepetitionCount(pickupIdx) == 0) {
                malformed(context, "pickup_datetime NULL");
            }
            if (row.getFieldRepetitionCount(pickupLocationIdx) == 0) {
                malformed(context, "pickup_location_id NULL");
            }
            if (row.getFieldRepetitionCount(dropoffLocationIdx) == 0) {
                malformed(context, "dropoff_location_id NULL");
            }
            long pickupMicros = row.getLong(pickupIdx, 0);
            int origin = row.getInteger(pickupLocationIdx, 0);
            int destination = row.getInteger(dropoffLocationIdx, 0);
            if (origin < 1 || origin > 265) {
                malformed(context, "pickup_location_id hors 1..265 : " + origin);
            }
            if (destination < 1 || destination > 265) {
                malformed(context, "dropoff_location_id hors 1..265 : " + destination);
            }
            outKey.set(JsonUtil.floorToDayMicros(pickupMicros), origin, destination);
            context.write(outKey, one);
            context.getCounter(GROUP, "ROWS_EMITTED").increment(1);
        }
    }

    public static class OdCombiner extends Reducer<DayOdKey, LongWritable, DayOdKey, LongWritable> {
        @Override
        protected void reduce(DayOdKey key, Iterable<LongWritable> values, Context context)
                throws IOException, InterruptedException {
            long sum = 0L;
            for (LongWritable value : values) {
                sum += value.get();
            }
            context.write(key, new LongWritable(sum));
        }
    }

    public static class OdReducer extends Reducer<DayOdKey, LongWritable, NullWritable, Text> {
        private MultipleOutputs<NullWritable, Text> outputs;
        private String runId;
        private String datasetVersion;

        @Override
        protected void setup(Context context) {
            outputs = new MultipleOutputs<>(context);
            Configuration conf = context.getConfiguration();
            runId = conf.get(CFG_RUN_ID);
            datasetVersion = conf.get(CFG_DATASET_VERSION);
            if (runId == null || runId.isEmpty() || datasetVersion == null || datasetVersion.isEmpty()) {
                throw new IllegalStateException("nyc.run.id et nyc.dataset.version sont obligatoires");
            }
        }

        @Override
        protected void reduce(DayOdKey key, Iterable<LongWritable> values, Context context)
                throws IOException, InterruptedException {
            long tripCount = 0L;
            for (LongWritable value : values) {
                tripCount += value.get();
            }
            if (tripCount <= 0) {
                return;
            }
            outputs.write(OUT_OD, NullWritable.get(),
                    new Text(odJson(runId, datasetVersion, key, tripCount)), OD_BASE);
            context.getCounter(GROUP, "KEYS_REDUCED").increment(1);
        }

        static String odJson(String runId, String datasetVersion, DayOdKey key, long tripCount) {
            String periodStart = JsonUtil.isoFromNaiveMicros(key.getDayStartMicros());
            return "{\"dataset_version\":" + JsonUtil.quote(datasetVersion)
                    + ",\"run_id\":" + JsonUtil.quote(runId)
                    + ",\"period_start\":" + JsonUtil.quote(periodStart)
                    + ",\"period_grain\":" + JsonUtil.quote(PERIOD_GRAIN)
                    + ",\"timezone\":" + JsonUtil.quote(JsonUtil.TIMEZONE)
                    + ",\"pickup_location_id\":" + key.getPickupLocationId()
                    + ",\"dropoff_location_id\":" + key.getDropoffLocationId()
                    + ",\"trip_count\":" + tripCount + "}";
        }

        @Override
        protected void cleanup(Context context) throws IOException, InterruptedException {
            if (outputs != null) {
                outputs.close();
            }
        }
    }

    @Override
    public int run(String[] args) throws Exception {
        if (args.length != 4) {
            System.err.println("Usage: JobB <clean-input-dir> <output-dir> <run-id> <dataset-version>");
            return 2;
        }
        Configuration conf = getConf();
        conf.set(ReadSupport.PARQUET_READ_SCHEMA, PROJECTION);
        conf.set(CFG_RUN_ID, args[2]);
        conf.set(CFG_DATASET_VERSION, args[3]);
        Job job = Job.getInstance(conf, "nyc-mobility-job-b-od-flows");
        job.setJarByClass(JobB.class);

        job.setInputFormatClass(ParquetInputFormat.class);
        ParquetInputFormat.setReadSupportClass(job, GroupReadSupport.class);
        FileInputFormat.addInputPath(job, new Path(args[0]));
        FileInputFormat.setInputDirRecursive(job, true);

        job.setMapperClass(OdMapper.class);
        job.setCombinerClass(OdCombiner.class);
        job.setReducerClass(OdReducer.class);
        job.setMapOutputKeyClass(DayOdKey.class);
        job.setMapOutputValueClass(LongWritable.class);
        job.setOutputKeyClass(NullWritable.class);
        job.setOutputValueClass(Text.class);
        job.setOutputFormatClass(TextOutputFormat.class);
        MultipleOutputs.addNamedOutput(job, OUT_OD, TextOutputFormat.class,
                NullWritable.class, Text.class);
        FileOutputFormat.setOutputPath(job, new Path(args[1]));

        return job.waitForCompletion(true) ? 0 : 1;
    }

    public static void main(String[] args) throws Exception {
        System.exit(ToolRunner.run(new Configuration(), new JobB(), args));
    }
}
