package org.nycmobility.poc;

import java.io.IOException;
import java.time.LocalDateTime;
import java.time.ZoneOffset;
import java.time.format.DateTimeFormatter;
import java.util.Locale;

import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.fs.Path;
import org.apache.hadoop.io.NullWritable;
import org.apache.hadoop.io.Text;
import org.apache.hadoop.mapreduce.Job;
import org.apache.hadoop.mapreduce.Mapper;
import org.apache.hadoop.mapreduce.lib.input.FileInputFormat;
import org.apache.hadoop.mapreduce.lib.output.FileOutputFormat;
import org.apache.hadoop.mapreduce.lib.output.TextOutputFormat;
import org.apache.parquet.example.data.Group;
import org.apache.parquet.example.data.simple.SimpleGroup;
import org.apache.parquet.hadoop.ParquetInputFormat;
import org.apache.parquet.hadoop.api.ReadSupport;
import org.apache.parquet.hadoop.example.GroupReadSupport;
import org.apache.parquet.schema.GroupType;
import org.apache.parquet.schema.PrimitiveType.PrimitiveTypeName;

/**
 * Mission 002 PoC: lit un Parquet avec ParquetInputFormat/GroupReadSupport
 * dans un job MapReduce YARN, sans reducer, et émet une ligne texte par
 * enregistrement pour vérifier colonnes, NULL, timestamps et doubles.
 *
 * Ce job est un PoC de lecture (map-only), pas un job analytique.
 */
public class ParquetReadPoC {
    private static final String NULL = "\\N";
    // Projection des seules colonnes lues (pruning Parquet) : les 9 autres ne sont pas lues.
    private static final String PROJECTION =
            "message nyc_mobility_projection {\n"
            + "  optional int32 VendorID;\n"
            + "  optional int64 tpep_pickup_datetime;\n"
            + "  optional int64 tpep_dropoff_datetime;\n"
            + "  optional int64 passenger_count;\n"
            + "  optional double trip_distance;\n"
            + "  optional int32 PULocationID;\n"
            + "  optional int32 DOLocationID;\n"
            + "  optional binary store_and_fwd_flag (STRING);\n"
            + "  optional double fare_amount;\n"
            + "  optional double total_amount;\n"
            + "  optional double cbd_congestion_fee;\n"
            + "}";
    private static final DateTimeFormatter ISO_MICROS =
            DateTimeFormatter.ofPattern("yyyy-MM-dd'T'HH:mm:ss.SSSSSS", Locale.ROOT);

    public static class ExtractMapper extends Mapper<Void, Group, NullWritable, Text> {
        private int vendorIdx, pickupIdx, dropoffIdx, passengerIdx, distanceIdx,
                puIdx, doIdx, flagIdx, fareIdx, totalIdx, cbdIdx;
        private boolean indexesResolved;

        private void resolveIndexes(GroupType schema) {
            vendorIdx = schema.getFieldIndex("VendorID");
            pickupIdx = schema.getFieldIndex("tpep_pickup_datetime");
            dropoffIdx = schema.getFieldIndex("tpep_dropoff_datetime");
            passengerIdx = schema.getFieldIndex("passenger_count");
            distanceIdx = schema.getFieldIndex("trip_distance");
            puIdx = schema.getFieldIndex("PULocationID");
            doIdx = schema.getFieldIndex("DOLocationID");
            flagIdx = schema.getFieldIndex("store_and_fwd_flag");
            fareIdx = schema.getFieldIndex("fare_amount");
            totalIdx = schema.getFieldIndex("total_amount");
            cbdIdx = schema.getFieldIndex("cbd_congestion_fee");
            indexesResolved = true;
        }

        private static boolean isNull(Group row, int fieldIdx) {
            return row.getFieldRepetitionCount(fieldIdx) == 0;
        }

        private static String int32(Group row, int idx) {
            return isNull(row, idx) ? NULL : Integer.toString(row.getInteger(idx, 0));
        }

        private static String int64(Group row, int idx) {
            return isNull(row, idx) ? NULL : Long.toString(row.getLong(idx, 0));
        }

        private static String epochMicrosToIso(long micros) {
            long seconds = Math.floorDiv(micros, 1_000_000L);
            int microsOfSecond = (int) Math.floorMod(micros, 1_000_000L);
            LocalDateTime ts = LocalDateTime.ofEpochSecond(seconds, microsOfSecond * 1_000, ZoneOffset.UTC);
            return ISO_MICROS.format(ts);
        }

        private static String timestampRaw(Group row, int idx) {
            return isNull(row, idx) ? NULL : String.valueOf(row.getLong(idx, 0));
        }

        private static String timestampIso(Group row, int idx) {
            return isNull(row, idx) ? NULL : epochMicrosToIso(row.getLong(idx, 0));
        }

        private static String doubleWithBits(Group row, int idx) {
            if (isNull(row, idx)) {
                return NULL;
            }
            double v = row.getDouble(idx, 0);
            return Double.toString(v) + "[" + Long.toHexString(Double.doubleToRawLongBits(v)) + "]";
        }

        private static String stringValue(Group row, int idx) {
            return isNull(row, idx) ? NULL : row.getBinary(idx, 0).toStringUsingUTF8();
        }

        @Override
        protected void map(Void key, Group row, Context context) throws IOException, InterruptedException {
            if (!indexesResolved) {
                resolveIndexes(((SimpleGroup) row).getType());
            }
            // Échec explicite si le fichier ne correspond pas au schéma attendu.
            PrimitiveTypeName pickupType = ((SimpleGroup) row).getType()
                    .getType(pickupIdx).asPrimitiveType().getPrimitiveTypeName();
            if (pickupType != PrimitiveTypeName.INT64) {
                throw new IOException("Type inattendu pour tpep_pickup_datetime: " + pickupType);
            }

            String line = String.join("\t",
                    int32(row, vendorIdx),
                    timestampRaw(row, pickupIdx),
                    timestampIso(row, pickupIdx),
                    timestampRaw(row, dropoffIdx),
                    timestampIso(row, dropoffIdx),
                    int64(row, passengerIdx),
                    doubleWithBits(row, distanceIdx),
                    int32(row, puIdx),
                    int32(row, doIdx),
                    stringValue(row, flagIdx),
                    doubleWithBits(row, fareIdx),
                    doubleWithBits(row, totalIdx),
                    doubleWithBits(row, cbdIdx));
            context.write(NullWritable.get(), new Text(line));
        }
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 2) {
            System.err.println("Usage: ParquetReadPoC <input-parquet-path> <output-path>");
            System.exit(2);
        }
        Configuration conf = new Configuration();
        conf.set(ReadSupport.PARQUET_READ_SCHEMA, PROJECTION);
        Job job = Job.getInstance(conf, "nyc-mobility-parquet-read-poc");
        job.setJarByClass(ParquetReadPoC.class);

        job.setInputFormatClass(ParquetInputFormat.class);
        ParquetInputFormat.setReadSupportClass(job, GroupReadSupport.class);
        FileInputFormat.addInputPath(job, new Path(args[0]));

        job.setMapperClass(ExtractMapper.class);
        job.setMapOutputKeyClass(NullWritable.class);
        job.setMapOutputValueClass(Text.class);
        job.setOutputKeyClass(NullWritable.class);
        job.setOutputValueClass(Text.class);
        job.setOutputFormatClass(TextOutputFormat.class);
        FileOutputFormat.setOutputPath(job, new Path(args[1]));
        // PoC de lecture uniquement : aucune agrégation, donc phase reduce inutile.
        job.setNumReduceTasks(0);

        boolean ok = job.waitForCompletion(true);
        System.exit(ok ? 0 : 1);
    }
}
