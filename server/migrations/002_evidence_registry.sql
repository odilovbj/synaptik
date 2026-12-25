-- Population evidence for NeuroMap. The rules below are enforced by the database, whatever program writes to it.
create table source (id uuid primary key default gen_random_uuid(), title text not null, url text not null, doi text, published_year int, licence text not null, retrieved_on date not null);
create table geography (id text primary key, name text not null, level text not null check (level in ('country','region','district')), unique (id, level));
create table observation (
  id uuid primary key default gen_random_uuid(), condition_code text not null, measure text not null, unit text not null, value numeric, low numeric, high numeric, interval_note text,
  geography_id text not null, geography_level text not null, period_start int not null, period_end int not null, population text, case_definition text, method text,
  evidence_class text not null check (evidence_class in ('measured_local','national_modeled','regional_modeled','registered','insufficient')), estimate_release text, source_id uuid not null references source,
  status text not null default 'draft' check (status in ('draft','quarantined','published','withdrawn')), extracted_by uuid references users, checked_by uuid references users, signed_off_by uuid references users, created timestamptz not null default now(),
  foreign key (geography_id, geography_level) references geography (id, level), check (period_end >= period_start),
  constraint national_stays_national check (evidence_class <> 'national_modeled' or geography_level = 'country'),
  constraint regional_stays_regional check (evidence_class <> 'regional_modeled' or geography_level <> 'country'),
  constraint a_gap_has_no_number check ((evidence_class = 'insufficient') = (value is null)),
  constraint complete_before_publishing check (status <> 'published' or (population is not null and method is not null and (evidence_class = 'insufficient' or case_definition is not null)
    and (evidence_class = 'insufficient' or num_nonnulls(low, high) = 2 or interval_note is not null) and extracted_by is not null and checked_by is not null and extracted_by <> checked_by and signed_off_by is not null)));
insert into geography (id, name, level) values ('UZ','Uzbekistan','country'),('UZ-QR','Karakalpakstan','region'),('UZ-AN','Andijan','region'),('UZ-BU','Bukhara','region'),('UZ-JI','Jizzakh','region'),('UZ-QA','Kashkadarya','region'),('UZ-NW','Navoi','region'),('UZ-NG','Namangan','region'),('UZ-SA','Samarkand','region'),('UZ-SU','Surkhandarya','region'),('UZ-SI','Syrdarya','region'),('UZ-TO','Tashkent region','region'),('UZ-FA','Fergana','region'),('UZ-XO','Khorezm','region'),('UZ-TK','Tashkent city','region');
