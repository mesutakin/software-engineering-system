-- Existing large production table; design a staged migration.
ALTER TABLE customer ADD COLUMN normalized_email VARCHAR(320) NOT NULL;
