package org.nycmobility.analytics;

import java.io.DataInput;
import java.io.DataOutput;
import java.io.IOException;
import java.util.Objects;

import org.apache.hadoop.io.WritableComparable;

/** Clé logique Job B : (day_start naïf en microsecondes, origin, destination). */
public class DayOdKey implements WritableComparable<DayOdKey> {
    private long dayStartMicros;
    private int pickupLocationId;
    private int dropoffLocationId;

    public DayOdKey() {}

    public DayOdKey(long dayStartMicros, int pickupLocationId, int dropoffLocationId) {
        this.dayStartMicros = dayStartMicros;
        this.pickupLocationId = pickupLocationId;
        this.dropoffLocationId = dropoffLocationId;
    }

    public long getDayStartMicros() {
        return dayStartMicros;
    }

    public int getPickupLocationId() {
        return pickupLocationId;
    }

    public int getDropoffLocationId() {
        return dropoffLocationId;
    }

    public void set(long dayStartMicros, int pickupLocationId, int dropoffLocationId) {
        this.dayStartMicros = dayStartMicros;
        this.pickupLocationId = pickupLocationId;
        this.dropoffLocationId = dropoffLocationId;
    }

    @Override
    public void write(DataOutput out) throws IOException {
        out.writeLong(dayStartMicros);
        out.writeInt(pickupLocationId);
        out.writeInt(dropoffLocationId);
    }

    @Override
    public void readFields(DataInput in) throws IOException {
        dayStartMicros = in.readLong();
        pickupLocationId = in.readInt();
        dropoffLocationId = in.readInt();
    }

    @Override
    public int compareTo(DayOdKey other) {
        int cmp = Long.compare(dayStartMicros, other.dayStartMicros);
        if (cmp != 0) {
            return cmp;
        }
        cmp = Integer.compare(pickupLocationId, other.pickupLocationId);
        if (cmp != 0) {
            return cmp;
        }
        return Integer.compare(dropoffLocationId, other.dropoffLocationId);
    }

    @Override
    public boolean equals(Object obj) {
        if (this == obj) {
            return true;
        }
        if (!(obj instanceof DayOdKey)) {
            return false;
        }
        DayOdKey other = (DayOdKey) obj;
        return dayStartMicros == other.dayStartMicros
                && pickupLocationId == other.pickupLocationId
                && dropoffLocationId == other.dropoffLocationId;
    }

    @Override
    public int hashCode() {
        return Objects.hash(dayStartMicros, pickupLocationId, dropoffLocationId);
    }

    @Override
    public String toString() {
        return JsonUtil.isoFromNaiveMicros(dayStartMicros)
                + "|" + pickupLocationId + "|" + dropoffLocationId;
    }
}
