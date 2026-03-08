import json, uuid, os
db = 'natillera_db.json'
if os.path.exists(db):
    try:
        with open(db, 'r', encoding='utf-8') as f:
            data = json.load(f)
            
        loan_payments = data.get('loan_payments', [])
        payments_set = set(p['loan_id'] for p in loan_payments)
        new_payments = []
        
        for l in data.get('loans', []):
            if l.get('paid_amount', 0) > 0 and l['id'] not in payments_set:
                new_payments.append({
                    'id': str(uuid.uuid4()),
                    'loan_id': l['id'],
                    'amount': l['paid_amount'],
                    'date': l['start_date']
                })
                
        if new_payments:
            data.setdefault('loan_payments', []).extend(new_payments)
            with open(db, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=4)
            print(f"Migrados {len(new_payments)} abonos historicos.")
        else:
            print("No hay abonos huérfanos.")
    except Exception as e:
        print(f"Error: {e}")
