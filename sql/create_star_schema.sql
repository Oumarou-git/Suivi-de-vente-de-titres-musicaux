-- ============================================
-- Modèle en étoile (Star Schema) - Vues SQL
-- Basé sur le Data Vault (Hubs, Links, Satellites)
-- Schema : star
-- ============================================

-- Création du schéma
CREATE SCHEMA IF NOT EXISTS datamart;


-- =============================
-- DIMENSION : dim_customer
-- =============================
CREATE OR REPLACE VIEW datamart.dim_customer AS
SELECT DISTINCT ON (hc.customerid)
    hc.customerid                       AS customer_id,
    sc.customerfirstname                AS prenom,
    sc.customerlastname                 AS nom,
    sc.customerfirstname || ' ' || sc.customerlastname AS nom_complet,
    sc.customercompany                  AS entreprise,
    sc.customeraddress                  AS adresse,
    sc.customercity                     AS ville,
    sc.customerstate                    AS region,
    sc.customercountry                  AS pays,
    sc.customerphone                    AS telephone,
    sc.customeremail                    AS email
FROM hub_customer hc
JOIN sat_customer sc ON hc.customer_hk = sc.customer_hk
ORDER BY hc.customerid, sc.loaddate DESC;


-- =============================
-- DIMENSION : dim_employee
-- =============================
CREATE OR REPLACE VIEW datamart.dim_employee AS
SELECT DISTINCT ON (he.employeeid)
    he.employeeid                       AS employee_id,
    se.employeefirstname                AS prenom,
    se.employeelastname                 AS nom,
    se.employeefirstname || ' ' || se.employeelastname AS nom_complet,
    se.employeetitle                    AS poste,
    se.employeeaddress                  AS adresse,
    se.employeecity                     AS ville,
    se.employeestate                    AS region,
    se.employeecountry                  AS pays,
    se.employeephone                    AS telephone,
    se.employeeemail                    AS email,
    se.employeebirthdate                AS date_naissance,
    se.employeehiredate                 AS date_embauche
FROM hub_employee he
JOIN sat_employee se ON he.employee_hk = se.employee_hk
ORDER BY he.employeeid, se.loaddate DESC;


-- =============================
-- DIMENSION : dim_track
-- =============================
CREATE OR REPLACE VIEW datamart.dim_track AS
SELECT
    ht.trackid                          AS track_id
FROM hub_track ht;


-- =============================
-- DIMENSION : dim_date
-- Générée à partir des dates de factures
-- =============================
CREATE OR REPLACE VIEW datamart.dim_date AS
SELECT DISTINCT
    TO_CHAR(si.invoicedate::date, 'YYYYMMDD')::int           AS date_id,
    si.invoicedate::date                                    AS date_complete,
    EXTRACT(YEAR FROM si.invoicedate::date)::int            AS annee,
    EXTRACT(QUARTER FROM si.invoicedate::date)::int         AS trimestre,
    EXTRACT(MONTH FROM si.invoicedate::date)::int           AS mois,
    TO_CHAR(si.invoicedate::date, 'TMMonth')                AS nom_mois,
    EXTRACT(WEEK FROM si.invoicedate::date)::int            AS semaine,
    EXTRACT(DOW FROM si.invoicedate::date)::int             AS jour_semaine,
    TO_CHAR(si.invoicedate::date, 'TMDay')                  AS nom_jour,
    EXTRACT(DAY FROM si.invoicedate::date)::int             AS jour,
    TO_CHAR(si.invoicedate::date, 'YYYY-Q')                 AS annee_trimestre,
    TO_CHAR(si.invoicedate::date, 'YYYY-MM')                AS annee_mois
FROM sat_invoice si
WHERE si.invoicedate IS NOT NULL;


-- =============================
-- DIMENSION : dim_geography
-- Extraite des adresses de facturation
-- =============================
CREATE OR REPLACE VIEW datamart.dim_geography AS
SELECT DISTINCT
    md5(
        COALESCE(si.billingcity, '') ||
        COALESCE(si.billingstate, '') ||
        COALESCE(si.billingcountry, '')
    )                                   AS geo_id,
    si.billingcity                      AS ville,
    si.billingstate                     AS region,
    si.billingcountry                   AS pays
FROM sat_invoice si
WHERE si.billingcountry IS NOT NULL;


-- =============================
-- TABLE DE FAITS : fact_sales
-- =============================
CREATE OR REPLACE VIEW datamart.fact_sales AS
SELECT
    -- Clés vers les dimensions
    hil.invoicelineid                   AS invoice_line_id,
    hi.invoiceid                        AS invoice_id,
    hc.customerid                       AS customer_id,
    he.employeeid                       AS employee_id,
    ht.trackid                          AS track_id,
    TO_CHAR(si.invoicedate::date, 'YYYYMMDD')::int AS date_id,
    md5(
        COALESCE(si.billingcity, '') ||
        COALESCE(si.billingstate, '') ||
        COALESCE(si.billingcountry, '')
    )                                   AS geo_id,

    -- Mesures
    sil.unitprice                       AS prix_unitaire,
    sil.quantity                        AS quantite,
    sil.unitprice * sil.quantity        AS montant_ligne

FROM hub_invoice_line hil

-- Satellite ligne de facture (mesures)
JOIN sat_invoice_line sil
    ON hil.invoiceline_hk = sil.invoiceline_hk

-- Link ligne → facture
JOIN link_invoice_line_invoice lili
    ON hil.invoiceline_hk = lili.invoiceline_hk

-- Hub + Satellite facture (date, adresse)
JOIN hub_invoice hi
    ON lili.invoice_hk = hi.invoice_hk
JOIN sat_invoice si
    ON hi.invoice_hk = si.invoice_hk

-- Link facture → client
JOIN link_invoice_customer lic
    ON hi.invoice_hk = lic.invoice_hk

-- Hub client
JOIN hub_customer hc
    ON lic.customer_hk = hc.customer_hk

-- Link client → employé
JOIN link_customer_employee lce
    ON hc.customer_hk = lce.customer_hk

-- Hub employé
JOIN hub_employee he
    ON lce.employee_hk = he.employee_hk

-- Link ligne → track
JOIN link_invoice_line_track lilt
    ON hil.invoiceline_hk = lilt.invoiceline_hk

-- Hub track
JOIN hub_track ht
    ON lilt.track_hk = ht.track_hk;


-- =============================
-- Vérification rapide
-- =============================
SELECT 'dim_customer' AS vue, COUNT(*) FROM datamart.dim_customer
UNION ALL SELECT 'dim_employee', COUNT(*) FROM datamart.dim_employee
UNION ALL SELECT 'dim_track', COUNT(*) FROM datamart.dim_track
UNION ALL SELECT 'dim_date', COUNT(*) FROM datamart.dim_date
UNION ALL SELECT 'dim_geography', COUNT(*) FROM datamart.dim_geography
UNION ALL SELECT 'fact_sales', COUNT(*) FROM datamart.fact_sales;
