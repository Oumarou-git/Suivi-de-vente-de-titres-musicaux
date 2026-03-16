-- ============================================
-- Modélisation Data Vault - Ventes musicales
-- Hubs, Links, Satellites avec HashKeys (DV 2.0)
-- ============================================

-- ========================
-- HUBS (PK = HashKey)
-- ========================

CREATE TABLE hub_customer (
    Customer_HK   CHAR(32) PRIMARY KEY,  -- hash de CustomerId
    CustomerId    INT NOT NULL,          -- clé métier
    LoadDate      TIMESTAMP NOT NULL,
    Source        VARCHAR(255) NOT NULL,
    CONSTRAINT uq_hub_customer_bk UNIQUE (CustomerId)
);

CREATE TABLE hub_employee (
    Employee_HK   CHAR(32) PRIMARY KEY,  -- hash de EmployeeId
    EmployeeId    INT NOT NULL,
    LoadDate      TIMESTAMP NOT NULL,
    Source        VARCHAR(255) NOT NULL,
    CONSTRAINT uq_hub_employee_bk UNIQUE (EmployeeId)
);

CREATE TABLE hub_invoice (
    Invoice_HK    CHAR(32) PRIMARY KEY,  -- hash de InvoiceId
    InvoiceId     INT NOT NULL,
    LoadDate      TIMESTAMP NOT NULL,
    Source        VARCHAR(255) NOT NULL,
    CONSTRAINT uq_hub_invoice_bk UNIQUE (InvoiceId)
);

CREATE TABLE hub_invoice_line (
    InvoiceLine_HK CHAR(32) PRIMARY KEY, -- hash de InvoiceLineId
    InvoiceLineId  INT NOT NULL,
    LoadDate       TIMESTAMP NOT NULL,
    Source         VARCHAR(255) NOT NULL,
    CONSTRAINT uq_hub_invoice_line_bk UNIQUE (InvoiceLineId)
);

CREATE TABLE hub_track (
    Track_HK    CHAR(32) PRIMARY KEY,    -- hash de TrackId
    TrackId     INT NOT NULL,
    LoadDate    TIMESTAMP NOT NULL,
    Source      VARCHAR(255) NOT NULL,
    CONSTRAINT uq_hub_track_bk UNIQUE (TrackId)
);


-- ========================
-- LINKS (PK = HashKey du lien, FKs = HashKeys des hubs)
-- ========================

-- Une facture appartient à un client
CREATE TABLE link_invoice_customer (
    LinkInvoiceCustomer_HK CHAR(32) PRIMARY KEY, -- hash (Invoice_HK + Customer_HK)
    Invoice_HK             CHAR(32) NOT NULL,
    Customer_HK            CHAR(32) NOT NULL,
    LoadDate               TIMESTAMP NOT NULL,
    Source                 VARCHAR(255) NOT NULL,
    CONSTRAINT fk_link_ic_invoice
        FOREIGN KEY (Invoice_HK) REFERENCES hub_invoice(Invoice_HK),
    CONSTRAINT fk_link_ic_customer
        FOREIGN KEY (Customer_HK) REFERENCES hub_customer(Customer_HK)
);

-- Une ligne de facture est liée à une facture
CREATE TABLE link_invoice_line_invoice (
    LinkInvoiceLineInvoice_HK CHAR(32) PRIMARY KEY, -- hash (InvoiceLine_HK + Invoice_HK)
    InvoiceLine_HK            CHAR(32) NOT NULL,
    Invoice_HK                CHAR(32) NOT NULL,
    LoadDate                  TIMESTAMP NOT NULL,
    Source                    VARCHAR(255) NOT NULL,
    CONSTRAINT fk_link_ili_invoice_line
        FOREIGN KEY (InvoiceLine_HK) REFERENCES hub_invoice_line(InvoiceLine_HK),
    CONSTRAINT fk_link_ili_invoice
        FOREIGN KEY (Invoice_HK) REFERENCES hub_invoice(Invoice_HK)
);

-- Une ligne de facture concerne un titre musical
CREATE TABLE link_invoice_line_track (
    LinkInvoiceLineTrack_HK CHAR(32) PRIMARY KEY, -- hash (InvoiceLine_HK + Track_HK)
    InvoiceLine_HK          CHAR(32) NOT NULL,
    Track_HK                CHAR(32) NOT NULL,
    LoadDate                TIMESTAMP NOT NULL,
    Source                  VARCHAR(255) NOT NULL,
    CONSTRAINT fk_link_ilt_invoice_line
        FOREIGN KEY (InvoiceLine_HK) REFERENCES hub_invoice_line(InvoiceLine_HK),
    CONSTRAINT fk_link_ilt_track
        FOREIGN KEY (Track_HK) REFERENCES hub_track(Track_HK)
);

-- Un client est suivi par un employé (représentant)
CREATE TABLE link_customer_employee (
    LinkCustomerEmployee_HK CHAR(32) PRIMARY KEY, -- hash (Customer_HK + Employee_HK)
    Customer_HK             CHAR(32) NOT NULL,
    Employee_HK             CHAR(32) NOT NULL,
    LoadDate                TIMESTAMP NOT NULL,
    Source                  VARCHAR(255) NOT NULL,
    CONSTRAINT fk_link_ce_customer
        FOREIGN KEY (Customer_HK) REFERENCES hub_customer(Customer_HK),
    CONSTRAINT fk_link_ce_employee
        FOREIGN KEY (Employee_HK) REFERENCES hub_employee(Employee_HK)
);

-- Hiérarchie : un employé rend compte à un manager
CREATE TABLE link_employee_reports_to (
    LinkEmployeeReportsTo_HK CHAR(32) PRIMARY KEY, -- hash (Employee_HK + Manager_HK)
    Employee_HK              CHAR(32) NOT NULL,
    Manager_HK               CHAR(32) NOT NULL,
    LoadDate                 TIMESTAMP NOT NULL,
    Source                   VARCHAR(255) NOT NULL,
    CONSTRAINT fk_link_er_employee
        FOREIGN KEY (Employee_HK) REFERENCES hub_employee(Employee_HK),
    CONSTRAINT fk_link_er_manager
        FOREIGN KEY (Manager_HK) REFERENCES hub_employee(Employee_HK)
);


-- ========================
-- SATELLITES (FK = HashKey du hub)
-- ========================

-- Attributs descriptifs du client
CREATE TABLE sat_customer (
    SatCustomerId     SERIAL PRIMARY KEY,
    Customer_HK       CHAR(32) NOT NULL REFERENCES hub_customer(Customer_HK),
    CustomerFirstName VARCHAR(255),
    CustomerLastName  VARCHAR(255),
    CustomerCompany   VARCHAR(255),
    CustomerAddress   VARCHAR(255),
    CustomerCity      VARCHAR(255),
    CustomerState     VARCHAR(255),
    CustomerCountry   VARCHAR(255),
    CustomerPhone     VARCHAR(50),
    CustomerEmail     VARCHAR(255),
    LoadDate          TIMESTAMP NOT NULL,
    Source            VARCHAR(255) NOT NULL
);

-- Attributs descriptifs de l'employé
CREATE TABLE sat_employee (
    SatEmployeeId     SERIAL PRIMARY KEY,
    Employee_HK       CHAR(32) NOT NULL REFERENCES hub_employee(Employee_HK),
    EmployeeFirstName VARCHAR(255),
    EmployeeLastName  VARCHAR(255),
    EmployeeBirthDate DATE,
    EmployeeHireDate  DATE,
    EmployeeTitle     VARCHAR(255),
    EmployeeAddress   VARCHAR(255),
    EmployeeCity      VARCHAR(255),
    EmployeeState     VARCHAR(255),
    EmployeeCountry   VARCHAR(255),
    EmployeePhone     VARCHAR(50),
    EmployeeFax       VARCHAR(50),
    EmployeeEmail     VARCHAR(255),
    LoadDate          TIMESTAMP NOT NULL,
    Source            VARCHAR(255) NOT NULL
);

-- Attributs descriptifs de la facture (entête)
CREATE TABLE sat_invoice (
    SatInvoiceId       SERIAL PRIMARY KEY,
    Invoice_HK         CHAR(32) NOT NULL REFERENCES hub_invoice(Invoice_HK),
    InvoiceDate        TIMESTAMP,
    BillingAddress     VARCHAR(255),
    BillingCity        VARCHAR(255),
    BillingCountry     VARCHAR(255),
    BillingPostalCode  VARCHAR(50),
    BillingState       VARCHAR(255),
    LoadDate           TIMESTAMP NOT NULL,
    Source             VARCHAR(255) NOT NULL
);

-- Attributs descriptifs de la ligne de facture
CREATE TABLE sat_invoice_line (
    SatInvoiceLineId SERIAL PRIMARY KEY,
    InvoiceLine_HK   CHAR(32) NOT NULL REFERENCES hub_invoice_line(InvoiceLine_HK),
    UnitPrice        NUMERIC(10,2),
    Quantity         INT,
    LoadDate         TIMESTAMP NOT NULL,
    Source           VARCHAR(255) NOT NULL
);

