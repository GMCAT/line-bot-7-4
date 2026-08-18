-- PostgreSQL ฐานหลักเพียงฐานเดียว
-- โครงสร้างตรงกับ Prisma models Organization และ Contact

CREATE TABLE IF NOT EXISTS organizations (
    id SERIAL PRIMARY KEY,
    name TEXT NOT NULL,
    code TEXT UNIQUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

DO $$ BEGIN
    CREATE TYPE "ContactRole" AS ENUM ('PRIMARY', 'SECONDARY');
EXCEPTION WHEN duplicate_object THEN NULL;
END $$;

DO $$ BEGIN
    CREATE TYPE "ContactType" AS ENUM (
        'GENERAL', 'EMERGENCY', 'MAINTENANCE', 'IT_SUPPORT', 'LAB_SUPPORT', 'VENDOR', 'OTHER'
    );
EXCEPTION WHEN duplicate_object THEN NULL;
END $$;

CREATE TABLE IF NOT EXISTS contacts (
    id SERIAL PRIMARY KEY,
    organization_id INTEGER NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    name TEXT NOT NULL,
    phone TEXT,
    email TEXT,
    line_id TEXT,
    position TEXT,
    contact_role "ContactRole" NOT NULL DEFAULT 'SECONDARY',
    contact_type "ContactType" NOT NULL DEFAULT 'GENERAL',
    is_available_24h BOOLEAN NOT NULL DEFAULT false,
    note TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_contacts_organization_id ON contacts(organization_id);
CREATE INDEX IF NOT EXISTS idx_contacts_contact_role ON contacts(contact_role);
CREATE INDEX IF NOT EXISTS idx_contacts_contact_type ON contacts(contact_type);
