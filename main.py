import sys
from manager import NatilleraManager

def print_menu():
    print("\n" + "="*50)
    print(" 🌟 SISTEMA DE GESTIÓN NATILLERA LA UNIÓN 🌟")
    print("="*50)
    print("1. Agregar Participante")
    print("2. Registrar Aporte")
    print("3. Registrar Préstamo")
    print("4. Ingresar Recaudo Rifa")
    print("5. Solicitar Retiro de Fondos")
    print("6. Ver Dashboard / Fondo Común")
    print("7. Generar Reporte de Mora (WhatsApp)")
    print("8. Ver Liquidación Final (Proyección)")
    print("9. Expulsar Participante por Mora")
    print("0. Salir")
    print("="*50)

def main():
    manager = NatilleraManager()

    while True:
        print_menu()
        opcion = input("Seleccione una opción: ")

        try:
            if opcion == "1":
                _id = input("ID/Cédula del Participante: ")
                nombre = input("Nombre completo: ")
                cupos = int(input("Número de cupos (default 1): ") or "1")
                manager.add_participant(_id, nombre, cupos)
                print(f"✅ Participante {nombre} agregado exitosamente.")

            elif opcion == "2":
                _id = input("ID del Participante: ")
                monto = float(input("Valor del aporte: "))
                try:
                    manager.add_contribution(_id, monto)
                    print("✅ Aporte registrado correctamente.")
                except ValueError as e:
                    print(f"❌ Error al registrar aporte: {e}")

            elif opcion == "3":
                is_socio_input = input("¿El solicitante es un socio? (s/n): ").lower()
                is_partner = is_socio_input == 's'
                applicant = input("Nombre del solicitante: ")
                amount = float(input("Monto del préstamo: "))
                
                p_id = None
                if is_partner:
                    p_id = input("ID del socio: ")
                
                try:
                    loan = manager.add_loan(amount, applicant, is_partner, p_id)
                    print(f"✅ Préstamo registrado. Tasa aplicada: {loan.interest_rate*100}%")
                except ValueError as e:
                    print(f"❌ Error: {e}")

            elif opcion == "4":
                recaudo = float(input("Valor total recaudado en la rifa: "))
                raffle = manager.add_raffle(recaudo)
                print(f"✅ Rifa registrada. Al fondo común: ${raffle.fondo_amount}, Para el ganador: ${raffle.winner_amount}")

            elif opcion == "5":
                _id = input("ID del Participante: ")
                monto = float(input("Monto a retirar: "))
                try:
                    req = manager.request_withdrawal(_id, monto)
                    print(f"✅ Solicitud de retiro creada. Estará disponible el: {req.request_date} + 14 días.")
                except ValueError as e:
                    print(f"❌ Error: {e}")

            elif opcion == "6":
                estado = manager.get_fondo_comun_total()
                print("\n📊 DASHBOARD FONDO COMÚN:")
                for k, v in estado.items():
                    print(f" - {k}: ${v:,.2f}")
                
            elif opcion == "7":
                reporte = manager.report_quien_debe()
                print("\n📱 " + reporte)

            elif opcion == "8":
                liquidacion = manager.calcular_liquidacion()
                print("\n" + liquidacion)

            elif opcion == "9":
                _id = input("ID del Socio a expulsar: ")
                manager.expel_participant(_id)
                print("✅ Socio expulsado (perdió intereses acumulados según Regla 6).")

            elif opcion == "0":
                print("Saliendo del sistema...")
                sys.exit(0)
            else:
                print("❌ Opción inválida.")
                
        except Exception as e:
            print(f"❌ Ocurrió un error inesperado: {e}")

if __name__ == "__main__":
    main()
