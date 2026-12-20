from database.connection import get_connection


def seed_categories(connection):
    categories = [
        ("Costilla", "Productos de costilla"),
        ("Salchipapa", "Productos de salchipapa"),
        ("Empanadas", "Productos de empanadas"),
        ("Bebidas", "Bebidas"),
        ("Salsa", "Salsas y adicionales"),
    ]

    for name, description in categories:
        connection.execute(
            """
            INSERT OR IGNORE INTO categories (name, description)
            VALUES (?, ?)
            """,
            (name, description),
        )


def seed_products(connection):
    products = [
        ("MON001", "Cj. Costilla llevar", "Costilla", "product", 9000),
        ("MON002", "Costilla plato", "Costilla", "product", 8500),
        ("MON003", "Cj. Salch. llevar", "Salchipapa", "product", 6500),
        ("MON004", "Pl. Salch. Comer", "Salchipapa", "product", 6000),
        ("MON005", "Vs Blanco Salch", "Salchipapa", "product", 3000),
        ("MON006", "Empanadas", "Empanadas", "product", 1000),
        ("MON007", "Tinto/Gaseosa", "Bebidas", "product", 1000),
        ("MON008", "Salsa", "Salsa", "product", 2000),
    ]

    for code, name, category_name, product_type, price in products:

        category = connection.execute(
            "SELECT id FROM categories WHERE name = ?",
            (category_name,),
        ).fetchone()

        connection.execute(
            """
            INSERT OR IGNORE INTO products (
                code,
                name,
                category_id,
                product_type,
                sale_price
            )
            VALUES (?, ?, ?, ?, ?)
            """,
            (code, name, category["id"], product_type, price),
        )


def main():
    connection = get_connection()

    try:
        with connection:
            seed_categories(connection)
            seed_products(connection)

        print("Catálogo inicial de Monchitos cargado correctamente.")

    except Exception as error:
        print(f"Error al cargar el catálogo: {error}")

    finally:
        connection.close()


if __name__ == "__main__":
    main()