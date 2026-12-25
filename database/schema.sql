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
    shift_id INTEGER,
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
        REFERENCES third_parties(id),
        
    FOREIGN KEY (shift_id)
    REFERENCES cash_shifts(id)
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
    account_id INTEGER,
    shift_id INTEGER,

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
        REFERENCES sales(id),

    FOREIGN KEY (account_id)
        REFERENCES financial_accounts(id),
    
    FOREIGN KEY (shift_id)
    REFERENCES cash_shifts(id)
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

-- ============================================
-- CONTROL DE INVENTARIO
-- ============================================

CREATE TABLE IF NOT EXISTS inventory (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    product_id INTEGER NOT NULL UNIQUE,
    stock_quantity REAL NOT NULL DEFAULT 0
        CHECK (stock_quantity >= 0),
    minimum_stock REAL NOT NULL DEFAULT 0
        CHECK (minimum_stock >= 0),
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,

    FOREIGN KEY (product_id)
        REFERENCES products(id)
);


CREATE TABLE IF NOT EXISTS inventory_movements (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    product_id INTEGER NOT NULL,
    movement_type TEXT NOT NULL
        CHECK (
            movement_type IN (
                'purchase',
                'sale',
                'adjustment_in',
                'adjustment_out',
                'sale_return',
                'purchase_return'
            )
        ),
    quantity REAL NOT NULL
        CHECK (quantity > 0),
    previous_stock REAL NOT NULL
        CHECK (previous_stock >= 0),
    new_stock REAL NOT NULL
        CHECK (new_stock >= 0),
    reference TEXT,
    purchase_id INTEGER,
    notes TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,

    FOREIGN KEY (product_id)
        REFERENCES products(id),

    FOREIGN KEY (purchase_id)
        REFERENCES purchases(id)
);


-- ============================================
-- ÍNDICES DE INVENTARIO
-- ============================================

CREATE INDEX IF NOT EXISTS idx_inventory_product
ON inventory(product_id);

CREATE INDEX IF NOT EXISTS idx_inventory_movements_product
ON inventory_movements(product_id);

CREATE INDEX IF NOT EXISTS idx_inventory_movements_date
ON inventory_movements(created_at);

CREATE INDEX IF NOT EXISTS idx_inventory_movements_type
ON inventory_movements(movement_type);


-- ============================================
-- COMPRAS
-- ============================================

CREATE TABLE IF NOT EXISTS purchases (
    id INTEGER PRIMARY KEY AUTOINCREMENT,

    purchase_number TEXT NOT NULL UNIQUE,
    third_party_id INTEGER NOT NULL,

    invoice_number TEXT NOT NULL,
    purchase_date TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,

    payment_condition TEXT NOT NULL
        CHECK (
            payment_condition IN ('cash', 'credit', 'partial')
        ),

    subtotal INTEGER NOT NULL DEFAULT 0
        CHECK (subtotal >= 0),

    discount INTEGER NOT NULL DEFAULT 0
        CHECK (discount >= 0),

    total INTEGER NOT NULL DEFAULT 0
        CHECK (total >= 0),

    status TEXT NOT NULL DEFAULT 'draft'
        CHECK (
            status IN ('draft', 'confirmed', 'cancelled')
        ),

    notes TEXT,

    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,

    FOREIGN KEY (third_party_id)
        REFERENCES third_parties(id)
);


-- ============================================
-- DETALLES DE COMPRAS
-- ============================================

CREATE TABLE IF NOT EXISTS purchase_details (
    id INTEGER PRIMARY KEY AUTOINCREMENT,

    purchase_id INTEGER NOT NULL,
    product_id INTEGER NOT NULL,

    product_name TEXT NOT NULL,

    quantity REAL NOT NULL
        CHECK (quantity > 0),

    unit_cost INTEGER NOT NULL
        CHECK (unit_cost >= 0),

    discount INTEGER NOT NULL DEFAULT 0
        CHECK (discount >= 0),

    subtotal INTEGER NOT NULL
        CHECK (subtotal >= 0),

    FOREIGN KEY (purchase_id)
        REFERENCES purchases(id),

    FOREIGN KEY (product_id)
        REFERENCES products(id)
);


-- ============================================
-- PAGOS DE COMPRAS
-- ============================================

CREATE TABLE IF NOT EXISTS purchase_payments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,

    purchase_id INTEGER NOT NULL,
    account_id INTEGER NOT NULL,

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
    notes TEXT,

    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,

    FOREIGN KEY (purchase_id)
        REFERENCES purchases(id),

    FOREIGN KEY (account_id)
        REFERENCES financial_accounts(id)
);


-- ============================================
-- ÍNDICES DE COMPRAS
-- ============================================

CREATE INDEX IF NOT EXISTS idx_purchases_supplier
ON purchases(third_party_id);

CREATE INDEX IF NOT EXISTS idx_purchases_date
ON purchases(purchase_date);

CREATE INDEX IF NOT EXISTS idx_purchases_status
ON purchases(status);

CREATE INDEX IF NOT EXISTS idx_purchase_details_purchase
ON purchase_details(purchase_id);

CREATE INDEX IF NOT EXISTS idx_purchase_details_product
ON purchase_details(product_id);

CREATE INDEX IF NOT EXISTS idx_purchase_payments_purchase
ON purchase_payments(purchase_id);



-- ============================================
-- CUENTAS FINANCIERAS
-- ============================================

CREATE TABLE IF NOT EXISTS financial_accounts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,

    account_name TEXT NOT NULL,

    account_type TEXT NOT NULL
        CHECK (
            account_type IN (
                'cash',
                'bank',
                'digital_wallet',
                'other'
            )
        ),

    opening_balance INTEGER NOT NULL DEFAULT 0
        CHECK (opening_balance >= 0),

    current_balance INTEGER NOT NULL DEFAULT 0,

    is_active INTEGER NOT NULL DEFAULT 1,

    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);


-- ============================================
-- MOVIMIENTOS FINANCIEROS
-- ============================================

CREATE TABLE IF NOT EXISTS financial_movements (
    id INTEGER PRIMARY KEY AUTOINCREMENT,

    account_id INTEGER NOT NULL,

    movement_type TEXT NOT NULL
        CHECK (
            movement_type IN (
                'income',
                'expense'
            )
        ),

    amount INTEGER NOT NULL
        CHECK (amount > 0),

    reference_type TEXT,
    reference_id INTEGER,

    notes TEXT,

    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,

    FOREIGN KEY (account_id)
        REFERENCES financial_accounts(id)
);


-- ============================================
-- ÍNDICES FINANCIEROS
-- ============================================

CREATE INDEX IF NOT EXISTS idx_financial_movements_account
ON financial_movements(account_id);

CREATE INDEX IF NOT EXISTS idx_financial_movements_date
ON financial_movements(created_at);

CREATE INDEX IF NOT EXISTS idx_financial_movements_type
ON financial_movements(movement_type);

-- ============================================
-- CONTROL DE GASTOS
-- ============================================

CREATE TABLE IF NOT EXISTS expenses (
    id INTEGER PRIMARY KEY AUTOINCREMENT,

    expense_number TEXT NOT NULL UNIQUE,

    account_id INTEGER NOT NULL,
    shift_id INTEGER,

    category TEXT NOT NULL,

    description TEXT NOT NULL,

    amount INTEGER NOT NULL
        CHECK (amount > 0),

    expense_date TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,

    reference TEXT,

    notes TEXT,

    status TEXT NOT NULL DEFAULT 'paid'
        CHECK (
            status IN ('paid', 'cancelled')
        ),

    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,

    FOREIGN KEY (account_id)
        REFERENCES financial_accounts(id),
    
    FOREIGN KEY (shift_id)
    REFERENCES cash_shifts(id)
);


-- ============================================
-- ÍNDICES DE GASTOS
-- ============================================

CREATE INDEX IF NOT EXISTS idx_expenses_date
ON expenses(expense_date);

CREATE INDEX IF NOT EXISTS idx_expenses_category
ON expenses(category);

CREATE INDEX IF NOT EXISTS idx_expenses_status
ON expenses(status);


-- ============================================
-- CONTROL DE TURNOS Y CIERRES DE CAJA
-- ============================================

CREATE TABLE IF NOT EXISTS cash_shifts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,

    shift_date TEXT NOT NULL,

    shift_type TEXT NOT NULL
        CHECK (shift_type IN ('morning', 'afternoon')),

    status TEXT NOT NULL DEFAULT 'open'
        CHECK (status IN ('open', 'closed')),

    opening_cash INTEGER NOT NULL DEFAULT 0
        CHECK (opening_cash >= 0),

    closing_cash INTEGER
        CHECK (closing_cash >= 0),

    expected_cash INTEGER
        CHECK (expected_cash >= 0),

    cash_difference INTEGER,

    opened_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,

    closed_at TEXT,

    notes TEXT,

    opened_by INTEGER,
    closed_by INTEGER,

    FOREIGN KEY (opened_by) REFERENCES users(id),
    FOREIGN KEY (closed_by) REFERENCES users(id),

    UNIQUE (shift_date, shift_type)
);

CREATE INDEX IF NOT EXISTS idx_cash_shifts_date
ON cash_shifts(shift_date);

CREATE INDEX IF NOT EXISTS idx_cash_shifts_status
ON cash_shifts(status);

-- ============================================
-- INVENTARIO POR UBICACIONES
-- ============================================

CREATE TABLE IF NOT EXISTS inventory_locations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    product_id INTEGER NOT NULL,
    location TEXT NOT NULL
        CHECK (location IN ('warehouse', 'store')),
    stock_quantity REAL NOT NULL DEFAULT 0
        CHECK (stock_quantity >= 0),
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,

    FOREIGN KEY (product_id) REFERENCES products(id),

    UNIQUE (product_id, location)
);

CREATE TABLE IF NOT EXISTS inventory_location_movements (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    product_id INTEGER NOT NULL,
    movement_type TEXT NOT NULL
        CHECK (
            movement_type IN (
                'transfer_in',
                'transfer_out',
                'sale',
                'damage',
                'adjustment'
            )
        ),
    source_location TEXT,
    destination_location TEXT,
    quantity REAL NOT NULL CHECK (quantity > 0),
    reference TEXT,
    shift_id INTEGER,
    notes TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,

    FOREIGN KEY (product_id) REFERENCES products(id),
    FOREIGN KEY (shift_id) REFERENCES cash_shifts(id)
);

CREATE INDEX IF NOT EXISTS idx_inventory_locations_product
ON inventory_locations(product_id);

CREATE INDEX IF NOT EXISTS idx_location_movements_product
ON inventory_location_movements(product_id);

CREATE INDEX IF NOT EXISTS idx_location_movements_shift
ON inventory_location_movements(shift_id);


-- ============================================
-- ENTREGAS Y LIQUIDACIONES POR TURNO
-- ============================================

CREATE TABLE IF NOT EXISTS product_deliveries (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    shift_id INTEGER NOT NULL UNIQUE,
    main_employee_id INTEGER,
    status TEXT NOT NULL DEFAULT 'open'
        CHECK (status IN ('open', 'settled')),
    total_sales INTEGER NOT NULL DEFAULT 0,
    total_damaged REAL NOT NULL DEFAULT 0,
    notes TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    settled_at TEXT,

    FOREIGN KEY (shift_id) REFERENCES cash_shifts(id),
    FOREIGN KEY (main_employee_id) REFERENCES employees(id)
);

CREATE TABLE IF NOT EXISTS delivery_employees (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    delivery_id INTEGER NOT NULL,
    employee_id INTEGER NOT NULL,

    FOREIGN KEY (delivery_id) REFERENCES product_deliveries(id),
    FOREIGN KEY (employee_id) REFERENCES employees(id),

    UNIQUE (delivery_id, employee_id)
);

CREATE TABLE IF NOT EXISTS delivery_details (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    delivery_id INTEGER NOT NULL,
    product_id INTEGER NOT NULL,
    delivered_quantity REAL NOT NULL
        CHECK (delivered_quantity > 0),
    returned_quantity REAL NOT NULL DEFAULT 0
        CHECK (returned_quantity >= 0),
    damaged_quantity REAL NOT NULL DEFAULT 0
        CHECK (damaged_quantity >= 0),
    sold_quantity REAL NOT NULL DEFAULT 0
        CHECK (sold_quantity >= 0),
    unit_price INTEGER NOT NULL
        CHECK (unit_price >= 0),

    FOREIGN KEY (delivery_id) REFERENCES product_deliveries(id),
    FOREIGN KEY (product_id) REFERENCES products(id),

    UNIQUE (delivery_id, product_id)
);

CREATE INDEX IF NOT EXISTS idx_product_deliveries_shift
ON product_deliveries(shift_id);

CREATE INDEX IF NOT EXISTS idx_delivery_details_delivery
ON delivery_details(delivery_id);

CREATE INDEX IF NOT EXISTS idx_delivery_employees_delivery
ON delivery_employees(delivery_id);