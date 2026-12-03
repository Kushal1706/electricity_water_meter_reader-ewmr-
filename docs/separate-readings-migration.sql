-- Separate meter readings by utility while keeping the current application compatible.
-- Run this ONCE in database mahe_metering_ewmr, in a maintenance window, as a
-- PostgreSQL role that owns the public schema objects. This is additive: the
-- existing meter_readings value columns remain the application source of truth.
-- Detail rows are backfilled and kept in sync by triggers until the API/ORM is
-- deliberately migrated to read/write the new tables.

BEGIN;

-- Prevent concurrent reading/type changes between backfill and trigger setup.
LOCK TABLE public.meter_readings, public.meters, public.meter_types
    IN SHARE ROW EXCLUSIVE MODE;

DO $$
BEGIN
    IF to_regclass('public.electricity_readings') IS NOT NULL
       OR to_regclass('public.water_readings') IS NOT NULL
       OR to_regclass('public.other_meter_readings') IS NOT NULL THEN
        RAISE EXCEPTION 'A target reading table already exists; inspect the database before running this migration';
    END IF;
END
$$;

ALTER TABLE public.meter_readings
    ADD COLUMN reading_kind varchar(20);

CREATE TABLE public.electricity_readings (
    reading_id bigint PRIMARY KEY,
    reading_value numeric(18, 6) NOT NULL,
    reading_unit varchar(30) NOT NULL,
    reading_timestamp timestamptz NOT NULL,
    ocr_value numeric(18, 6),
    ocr_confidence numeric(5, 4),
    ocr_response jsonb,
    CONSTRAINT fk_electricity_readings_parent
        FOREIGN KEY (reading_id) REFERENCES public.meter_readings(id) ON DELETE CASCADE
);

CREATE TABLE public.water_readings (
    reading_id bigint PRIMARY KEY,
    reading_value numeric(18, 6) NOT NULL,
    reading_unit varchar(30) NOT NULL,
    reading_timestamp timestamptz NOT NULL,
    ocr_value numeric(18, 6),
    ocr_confidence numeric(5, 4),
    ocr_response jsonb,
    CONSTRAINT fk_water_readings_parent
        FOREIGN KEY (reading_id) REFERENCES public.meter_readings(id) ON DELETE CASCADE
);

-- Keep support for user-defined meter types such as the existing Gas type.
CREATE TABLE public.other_meter_readings (
    reading_id bigint PRIMARY KEY,
    reading_value numeric(18, 6) NOT NULL,
    reading_unit varchar(30) NOT NULL,
    reading_timestamp timestamptz NOT NULL,
    ocr_value numeric(18, 6),
    ocr_confidence numeric(5, 4),
    ocr_response jsonb,
    CONSTRAINT fk_other_meter_readings_parent
        FOREIGN KEY (reading_id) REFERENCES public.meter_readings(id) ON DELETE CASCADE
);

-- Classify existing records using the meter's current type. Custom types map
-- to OTHER. The legacy columns stay intact, so this does not remove data.
UPDATE public.meter_readings AS r
SET reading_kind = CASE upper(t.name)
    WHEN 'ELECTRICITY' THEN 'ELECTRICITY'
    WHEN 'WATER' THEN 'WATER'
    ELSE 'OTHER'
END
FROM public.meters AS m
JOIN public.meter_types AS t ON t.id = m.meter_type_id
WHERE m.id = r.meter_id;

DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM public.meter_readings WHERE reading_kind IS NULL) THEN
        RAISE EXCEPTION 'Some readings could not be classified through meters and meter_types; no changes committed';
    END IF;
END
$$;

INSERT INTO public.electricity_readings
    (reading_id, reading_value, reading_unit, reading_timestamp,
     ocr_value, ocr_confidence, ocr_response)
SELECT id, reading_value, reading_unit, reading_timestamp,
       ocr_value, ocr_confidence, ocr_response
FROM public.meter_readings
WHERE reading_kind = 'ELECTRICITY';

INSERT INTO public.water_readings
    (reading_id, reading_value, reading_unit, reading_timestamp,
     ocr_value, ocr_confidence, ocr_response)
SELECT id, reading_value, reading_unit, reading_timestamp,
       ocr_value, ocr_confidence, ocr_response
FROM public.meter_readings
WHERE reading_kind = 'WATER';

INSERT INTO public.other_meter_readings
    (reading_id, reading_value, reading_unit, reading_timestamp,
     ocr_value, ocr_confidence, ocr_response)
SELECT id, reading_value, reading_unit, reading_timestamp,
       ocr_value, ocr_confidence, ocr_response
FROM public.meter_readings
WHERE reading_kind = 'OTHER';

ALTER TABLE public.meter_readings
    ALTER COLUMN reading_kind SET NOT NULL,
    ADD CONSTRAINT ck_meter_readings_reading_kind
        CHECK (reading_kind IN ('ELECTRICITY', 'WATER', 'OTHER'));

CREATE INDEX ix_electricity_readings_timestamp
    ON public.electricity_readings (reading_timestamp DESC);
CREATE INDEX ix_water_readings_timestamp
    ON public.water_readings (reading_timestamp DESC);
CREATE INDEX ix_other_meter_readings_timestamp
    ON public.other_meter_readings (reading_timestamp DESC);

-- Recompute classification before each parent write. The AFTER trigger mirrors
-- the parent values into exactly one matching detail table.
CREATE FUNCTION public.set_meter_reading_kind()
RETURNS trigger
LANGUAGE plpgsql
AS $$
DECLARE
    meter_type_name text;
BEGIN
    SELECT upper(t.name)
      INTO meter_type_name
      FROM public.meters AS m
      JOIN public.meter_types AS t ON t.id = m.meter_type_id
     WHERE m.id = NEW.meter_id;

    IF meter_type_name IS NULL THEN
        RAISE EXCEPTION 'Meter % or its meter type does not exist', NEW.meter_id
            USING ERRCODE = 'foreign_key_violation';
    END IF;

    NEW.reading_kind := CASE meter_type_name
        WHEN 'ELECTRICITY' THEN 'ELECTRICITY'
        WHEN 'WATER' THEN 'WATER'
        ELSE 'OTHER'
    END;
    RETURN NEW;
END
$$;

CREATE FUNCTION public.sync_meter_reading_detail()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
    DELETE FROM public.electricity_readings WHERE reading_id = NEW.id;
    DELETE FROM public.water_readings WHERE reading_id = NEW.id;
    DELETE FROM public.other_meter_readings WHERE reading_id = NEW.id;

    IF NEW.reading_kind = 'ELECTRICITY' THEN
        INSERT INTO public.electricity_readings
            (reading_id, reading_value, reading_unit, reading_timestamp,
             ocr_value, ocr_confidence, ocr_response)
        VALUES
            (NEW.id, NEW.reading_value, NEW.reading_unit, NEW.reading_timestamp,
             NEW.ocr_value, NEW.ocr_confidence, NEW.ocr_response);
    ELSIF NEW.reading_kind = 'WATER' THEN
        INSERT INTO public.water_readings
            (reading_id, reading_value, reading_unit, reading_timestamp,
             ocr_value, ocr_confidence, ocr_response)
        VALUES
            (NEW.id, NEW.reading_value, NEW.reading_unit, NEW.reading_timestamp,
             NEW.ocr_value, NEW.ocr_confidence, NEW.ocr_response);
    ELSE
        INSERT INTO public.other_meter_readings
            (reading_id, reading_value, reading_unit, reading_timestamp,
             ocr_value, ocr_confidence, ocr_response)
        VALUES
            (NEW.id, NEW.reading_value, NEW.reading_unit, NEW.reading_timestamp,
             NEW.ocr_value, NEW.ocr_confidence, NEW.ocr_response);
    END IF;
    RETURN NEW;
END
$$;

CREATE TRIGGER trg_meter_readings_set_kind
BEFORE INSERT OR UPDATE ON public.meter_readings
FOR EACH ROW EXECUTE FUNCTION public.set_meter_reading_kind();

CREATE TRIGGER trg_meter_readings_sync_detail
AFTER INSERT OR UPDATE ON public.meter_readings
FOR EACH ROW EXECUTE FUNCTION public.sync_meter_reading_detail();

-- If an administrator changes a meter's type, reclassify its existing readings
-- and let the parent sync trigger move them to the corresponding detail table.
CREATE FUNCTION public.resync_readings_after_meter_type_change()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
    IF OLD.meter_type_id IS DISTINCT FROM NEW.meter_type_id THEN
        UPDATE public.meter_readings
           SET reading_kind = reading_kind
         WHERE meter_id = NEW.id;
    END IF;
    RETURN NEW;
END
$$;

CREATE TRIGGER trg_meters_resync_readings
AFTER UPDATE OF meter_type_id ON public.meters
FOR EACH ROW EXECUTE FUNCTION public.resync_readings_after_meter_type_change();

-- A meter type rename can also change whether its readings are electricity,
-- water, or other, so reclassify those parent records as well.
CREATE FUNCTION public.resync_readings_after_meter_type_rename()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
    IF OLD.name IS DISTINCT FROM NEW.name THEN
        UPDATE public.meter_readings AS r
           SET reading_kind = r.reading_kind
          FROM public.meters AS m
         WHERE r.meter_id = m.id
           AND m.meter_type_id = NEW.id;
    END IF;
    RETURN NEW;
END
$$;

CREATE TRIGGER trg_meter_types_resync_readings
AFTER UPDATE OF name ON public.meter_types
FOR EACH ROW EXECUTE FUNCTION public.resync_readings_after_meter_type_rename();

COMMENT ON TABLE public.meter_readings IS
    'Shared identity, meter, creator, and audit fields for all readings; utility values are mirrored to a typed detail table.';
COMMENT ON COLUMN public.meter_readings.reading_kind IS
    'ELECTRICITY, WATER, or OTHER; derived from the linked meter type.';
COMMENT ON TABLE public.electricity_readings IS
    'Value, unit, timestamp, and OCR fields for electricity meter readings.';
COMMENT ON TABLE public.water_readings IS
    'Value, unit, timestamp, and OCR fields for water meter readings.';
COMMENT ON TABLE public.other_meter_readings IS
    'Value, unit, timestamp, and OCR fields for readings from custom meter types.';

-- Verify exactly one detail row exists for every current reading.
DO $$
BEGIN
    IF EXISTS (
        SELECT 1
        FROM public.meter_readings AS r
        LEFT JOIN public.electricity_readings AS e ON e.reading_id = r.id
        LEFT JOIN public.water_readings AS w ON w.reading_id = r.id
        LEFT JOIN public.other_meter_readings AS o ON o.reading_id = r.id
        WHERE (e.reading_id IS NOT NULL)::integer
            + (w.reading_id IS NOT NULL)::integer
            + (o.reading_id IS NOT NULL)::integer <> 1
    ) THEN
        RAISE EXCEPTION 'Reading detail backfill validation failed; no changes committed';
    END IF;
END
$$;

COMMIT;

-- After the application is changed and deployed to use the typed tables, a
-- separate contract migration can remove the mirrored legacy columns from
-- meter_readings. Do not drop them as part of this compatibility migration.
