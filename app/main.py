from database.connection import get_connection


def main():
    try:
        connection = get_connection()
        print("Conexión con SQLite establecida correctamente.")

        connection.close()

    except Exception as error:
        print(f"Error de conexión: {error}")


if __name__ == "__main__":
    main()