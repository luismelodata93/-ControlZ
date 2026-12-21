-- ==========================================
-- CONTROLZ - ESQUEMA INICIAL DE BASE DE DATOS
-- ==========================================

-- USUARIOS
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL CHECK (role IN ('admin', 'user')),
    is_active INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- CATEGORÍAS
CREATE TABLE IF NOT EXISTS categories (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    description TEXT,
    is_active INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- PRODUCTOS Y SERVICIOS
CREATE TABLE IF NOT EXISTS products (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    code TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL,
    category_id INTEGER NOT NULL,
    product_type TEXT NOT NULL
        CHECK (product_type IN ('product', 'service')),
    sale_price INTEGER NOT NULL DEFAULT 0
        CHECK (sale_price >= 0),
    is_active INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,

    FOREIGN KEY (category_id)
        REFERENCES categories(id)
);

-- ÍNDICES
CREATE INDEX IF NOT EXISTS idx_products_category
ON products(category_id);

CREATE INDEX IF NOT EXISTS idx_products_name
ON products(name);

-- ==========================================
-- PERSONAS
-- ==========================================

CREATE TABLE IF NOT EXISTS persons (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    document_type TEXT NOT NULL
        CHECK (document_type IN ('CC', 'CE', 'NIT', 'PAS', 'PPT', 'OTHER')),
    document_number TEXT NOT NULL,
    person_type TEXT NOT NULL
        CHECK (person_type IN ('natural', 'legal')),
    first_name TEXT,
    last_name TEXT,
    business_name TEXT,
    phone TEXT,
    email TEXT,
    address TEXT,
    city TEXT,
    is_active INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,

    UNIQUE (document_type, document_number)
);

-- ==========================================
-- CLIENTES Y PROVEEDORES
-- ==========================================

CREATE TABLE IF NOT EXISTS third_parties (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    person_id INTEGER NOT NULL UNIQUE,
    is_customer INTEGER NOT NULL DEFAULT 0,
    is_supplier INTEGER NOT NULL DEFAULT 0,
    is_active INTEGER NOT NULL DEFAULT 1
    CHECK (is_active IN (0, 1)),
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CHECK (is_customer IN (0, 1)),
    CHECK (is_supplier IN (0, 1)),
    CHECK (is_customer = 1 OR is_supplier = 1),

    FOREIGN KEY (person_id)
        REFERENCES persons(id)
);

-- ==========================================
-- EMPLEADOS
-- ==========================================

CREATE TABLE IF NOT EXISTS employees (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    person_id INTEGER NOT NULL UNIQUE,
    position TEXT,
    hire_date TEXT NOT NULL,
    base_salary INTEGER NOT NULL DEFAULT 0
        CHECK (base_salary >= 0),
    contract_type TEXT,
    is_active INTEGER NOT NULL DEFAULT 1
    CHECK (is_active IN (0, 1)),
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,

    FOREIGN KEY (person_id)
        REFERENCES persons(id)
);

-- ==========================================
-- ÍNDICES
-- ==========================================

CREATE INDEX IF NOT EXISTS idx_persons_document
ON persons(document_type, document_number);

CREATE INDEX IF NOT EXISTS idx_third_parties_person
ON third_parties(person_id);

CREATE INDEX IF NOT EXISTS idx_employees_person
ON employees(person_id);

-- ==========================================
-- VENTAS
-- ==========================================

CREATE TABLE IF NOT EXISTS sales (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    sale_number TEXT NOT NULL UNIQUE,
    third_party_id INTEGER NOT NULL,
    sale_date TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,

    subtotal INTEGER NOT NULL DEFAULT 0
        CHECK (subtotal >= 0),

    discount INTEGER NOT NULL DEFAULT 0
        CHECK (discount >= 0),

    total INTEGER NOT NULL DEFAULT 0
        CHECK (total >= 0),

    status TEXT NOT NULL DEFAULT 'paid'
        CHECK (status IN ('paid', 'partial', 'pending', 'cancelled')),

    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,

    FOREIGN KEY (third_party_id)
        REFERENCES third_parties(id)
);

-- ==========================================
-- DETALLES DE VENTA
-- ==========================================

CREATE TABLE IF NOT EXISTS sale_details (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    sale_id INTEGER NOT NULL,
    product_id INTEGER NOT NULL,

    product_name TEXT NOT NULL,

    quantity REAL NOT NULL
        CHECK (quantity > 0),

    unit_price INTEGER NOT NULL
        CHECK (unit_price >= 0),

    discount INTEGER NOT NULL DEFAULT 0
        CHECK (discount >= 0),

    subtotal INTEGER NOT NULL
        CHECK (subtotal >= 0),

    FOREIGN KEY (sale_id)
        REFERENCES sales(id),

    FOREIGN KEY (product_id)
        REFERENCES products(id)
);

-- ==========================================
-- PAGOS
-- ==========================================

CREATE TABLE IF NOT EXISTS payments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    sale_id INTEGER NOT NULL,

    payment_method TEXT NOT NULL
        CHECK (
            payment_method IN (
                'cash',
                'transfer',
                'card',
                'other'
            )
        ),

    amount INTEGER NOT NULL
        CHECK (amount > 0),

    payment_date TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,

    reference TEXT,

    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,

    FOREIGN KEY (sale_id)
        REFERENCES sales(id)
);

-- ==========================================
-- ÍNDICES DE VENTAS
-- ==========================================

CREATE INDEX IF NOT EXISTS idx_sales_third_party
ON sales(third_party_id);

CREATE INDEX IF NOT EXISTS idx_sales_date
ON sales(sale_date);

CREATE INDEX IF NOT EXISTS idx_sales_status
ON sales(status);

CREATE INDEX IF NOT EXISTS idx_sale_details_sale
ON sale_details(sale_id);

CREATE INDEX IF NOT EXISTS idx_payments_sale
ON payments(sale_id);