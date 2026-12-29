package org.nycmobility.analytics;

import java.io.DataInput;
import java.io.DataOutput;
import java.io.IOException;
import java.util.Objects;

import org.apache.hadoop.io.WritableComparable;

/** Clé logique Job A : (hour_start naïf en microsecondes, pickup_location_id). */
public class HourZoneKey implements WritableComparable<HourZoneKey> {
    private long hourStartMicros;
    private int pickupLocationId;

    public HourZoneKey() {}

    public HourZoneKey(long hourStartMicros, int pickupLocationId) {
        this.hourStartMicros = hourStartMicros;
        this.pickupLocationId = pickupLocationId;
    }

    public long getHourStartMicros() {
        return hourStartMicros;
    }

    public int getPickupLocationId() {
        return pickupLocationId;
    }

    public void set(long hourStartMicros, int pickupLocationId) {
        this.hourStartMicros = hourStartMicros;
        this.pickupLocationId = pickupLocationId;
    }

    @Override
    public void write(DataOutput out) throws IOException {
        out.writeLong(hourStartMicros);
        out.writeInt(pickupLocationId);
    }

    @Override
    public void readFields(DataInput in) throws IOException {
        hourStartMicros = in.readLong();
        pickupLocationId = in.readInt();
    }

    @Override
    public int compareTo(HourZoneKey other) {
        int cmp = Long.compare(hourStartMicros, other.hourStartMicros);
        if (cmp != 0) {
            return cmp;
        }
        return Integer.compare(pickupLocationId, other.pickupLocationId);
    }

    @Override
    public boolean equals(Object obj) {
        if (this == obj) {
            return true;
        }
        if (!(obj instanceof HourZoneKey)) {
            return false;
        }
        HourZoneKey other = (HourZoneKey) obj;
        return hourStartMicros == other.hourStartMicros
                && pickupLocationId == other.pickupLocationId;
    }

    @Override
    public int hashCode() {
        return Objects.hash(hourStartMicros, pickupLocationId);
    }

    @Override
    public String toString() {
        return JsonUtil.isoFromNaiveMicros(hourStartMicros) + "|" + pickupLocationId;
    }
}
