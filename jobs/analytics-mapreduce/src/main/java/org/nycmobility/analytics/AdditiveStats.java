package org.nycmobility.analytics;

import java.io.DataInput;
import java.io.DataOutput;
import java.io.IOException;

import org.apache.hadoop.io.Writable;

/** Agrégats additifs Job A — jamais de moyenne ni de médiane dans le mapper/combiner. */
public class AdditiveStats implements Writable {
    private long tripCount;
    private double sumDurationMin;
    private double sumDistanceMi;
    private long speedValidCount;
    private double sumSpeedMph;
    private long flaggedCount;

    public AdditiveStats() {}

    public void set(long tripCount, double sumDurationMin, double sumDistanceMi,
                    long speedValidCount, double sumSpeedMph, long flaggedCount) {
        this.tripCount = tripCount;
        this.sumDurationMin = sumDurationMin;
        this.sumDistanceMi = sumDistanceMi;
        this.speedValidCount = speedValidCount;
        this.sumSpeedMph = sumSpeedMph;
        this.flaggedCount = flaggedCount;
    }

    public void add(AdditiveStats other) {
        tripCount += other.tripCount;
        sumDurationMin += other.sumDurationMin;
        sumDistanceMi += other.sumDistanceMi;
        speedValidCount += other.speedValidCount;
        sumSpeedMph += other.sumSpeedMph;
        flaggedCount += other.flaggedCount;
    }

    public long getTripCount() {
        return tripCount;
    }

    public double getSumDurationMin() {
        return sumDurationMin;
    }

    public double getSumDistanceMi() {
        return sumDistanceMi;
    }

    public long getSpeedValidCount() {
        return speedValidCount;
    }

    public double getSumSpeedMph() {
        return sumSpeedMph;
    }

    public long getFlaggedCount() {
        return flaggedCount;
    }

    @Override
    public void write(DataOutput out) throws IOException {
        out.writeLong(tripCount);
        out.writeDouble(sumDurationMin);
        out.writeDouble(sumDistanceMi);
        out.writeLong(speedValidCount);
        out.writeDouble(sumSpeedMph);
        out.writeLong(flaggedCount);
    }

    @Override
    public void readFields(DataInput in) throws IOException {
        tripCount = in.readLong();
        sumDurationMin = in.readDouble();
        sumDistanceMi = in.readDouble();
        speedValidCount = in.readLong();
        sumSpeedMph = in.readDouble();
        flaggedCount = in.readLong();
    }
}
