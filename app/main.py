from database.connection import initialize_database


def main():
    try:
        initialize_database()
        print("Base de datos ControlZ inicializada correctamente.")
    except Exception as error:
        print(f"Error al inicializar la base de datos: {error}")


if __name__ == "__main__":
    main()