# Design Plan: Separate Utility Reading Tables

## Objective

Split electricity and water reading values into utility-specific tables while preserving the shared reading identity used by the current API. Keep support for custom meter types through an `other_meter_readings` detail table. This document describes the reviewed database shape and the phased application cutover.

## Current state

- `meter_readings` stores identity, meter, creator, value, unit, timestamp, OCR fields, and audit timestamps.
- The database has `ELECTRICITY`, `WATER`, and `Gas` meter types; the current database has two electricity readings, one water reading, and no Gas readings.
- API routes, CSV import, OCR endpoints, dashboard logic, ORM relationships, and tests consume the shared `MeterReading` model and `/api/v1/readings` contract.

## Proposed ER design

- Keep `meter_readings` as the shared identity/ownership record: `id`, `meter_id`, `captured_by`, `reading_kind`, `created_at`, `updated_at`.
- Store value, unit, timestamp, and OCR value/confidence/payload in one of three tables: `electricity_readings`, `water_readings`, or `other_meter_readings`.
- Each detail row uses `reading_id` as both its primary key and a cascading foreign key to `meter_readings.id`. The shared parent ID sequence keeps API reading IDs globally unique.
- Require exactly one matching detail row per parent. Keep `reading_kind`, the linked meter type, and the detail table consistent.

## Database script and rollout

The companion `separate-readings-migration.sql` is an additive compatibility migration. It creates the detail tables, classifies and copies existing data, adds comments and timestamp indexes, and installs triggers that keep the detail tables synchronized while the current application continues to read and write the legacy columns on `meter_readings`.

1. Back up the database and run the script once during a maintenance window. It takes write locks on readings, meters, and meter types while classifying and copying the rows.
2. Verify row counts and sample values across `meter_readings` and all three detail tables. Confirm `reading_kind` and meter types match.
3. Update SQLAlchemy models and API flows (list/get/create/update/delete, CSV import, OCR, and dashboard) to read/write the shared parent and matching detail row. Keep the response schema and shared IDs stable.
4. After the application cutover, replace transitional mirroring with the final ORM write path and remove the legacy value/OCR columns in a separate contract migration. Do not drop them as part of the supplied script.
5. Update frontend assumptions only if response fields change; ideally preserve the current shared reading response.

## Integrity and risks

| Concern | Plan |
|---|---|
| Custom meter types exist | Route all names other than ELECTRICITY/WATER to `other_meter_readings`, preserving current custom-type behavior. |
| A reading has no detail or multiple details | Transitional parent triggers remove stale detail rows and insert one matching detail in the same transaction. Add explicit subtype constraints in the final ORM/schema design. |
| Meter type changes after readings exist | The script reclassifies that meter's readings and moves their detail rows; `updated_at` changes through the existing audit trigger. Review this behavior with operators. |
| Legacy API still reads/writes `meter_readings` | The script retains and mirrors legacy columns. The application must be migrated before those columns are removed. |
| Rollback | The initial script is additive; removing the new tables and triggers leaves the original values in place. Test a rollback procedure before production rollout. |
| Large reading history | The script holds write locks while copying rows. For a large production table, use a staged/backfill process and schedule the cutover to limit write interruption. |

## Acceptance criteria for the eventual application cutover

- Every reading has one stable ID and exactly one utility detail row.
- Electricity, water, and custom meter readings remain supported.
- Existing API response fields, authorization, CSV import, OCR access, pagination, filtering, and dashboard totals continue to work.
- Migration and rollback preserve IDs, timestamps, units, values, and OCR payloads.
