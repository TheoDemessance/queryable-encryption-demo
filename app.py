import os
import streamlit as st
from dotenv import load_dotenv
from helpers import get_clients, build_kms_providers, ensure_encrypted_collection

load_dotenv()
provider = os.getenv('KMS_PROVIDER_NAME')
aws_id = os.getenv('AWS_ACCESS_KEY_ID', '')
aws_secret = os.getenv('AWS_SECRET_ACCESS_KEY', '')
aws_session = os.getenv('AWS_SESSION_TOKEN', '')

key_vault_namespace = f"{os.getenv('KEY_VAULT_DATABASE_NAME')}.{os.getenv('KEY_VAULT_COLLECTION_NAME')}"

crypt_shared_lib_path = os.getenv('SHARED_LIB_PATH')

st.set_page_config(page_title="MonogDB QE Demo")


with st.sidebar:
    st.header('Configuration')

    st.subheader("Local (si provider = local)")
    local_key_b64 = st.text_input("LOCAL_MASTER_KEY_B64 (96 bytes b64)", value=os.getenv("LOCAL_MASTER_KEY_B64", ""), type="password")

    db_name = st.text_input("Encrypted DB", value="medicalRecords")
    coll_name = st.text_input("Encrypted Collection", value="patients")

    connect = st.button("🔐 Connect & Prepare", type="primary")

if connect:
    try:
        kms_providers = build_kms_providers(provider, aws_id=aws_id, aws_secret=aws_secret, aws_session=aws_session) # Create the KMS provider object 
        cmk = {
            "key": os.getenv('AWS_KEY_ARN').strip(), 
            "region": os.getenv('AWS_KEY_REGION').strip()
        } if os.getenv('KMS_PROVIDER_NAME') == "aws" else {} # Create the CMK object

        enc_client, plain_client = get_clients(kms_providers, key_vault_namespace) # Instanciates the encrypted and plain clients
        
        st.session_state.update({
            "enc_client": enc_client,
            "plain_client": plain_client,
            "db_name": db_name,
            "coll_name": coll_name,
            "key_vault_ns": key_vault_namespace,
            "cmk": cmk,
            "kms_providers": kms_providers,
        })

        ensure_encrypted_collection(enc_client, db_name, coll_name, key_vault_namespace, provider, cmk, kms_providers) # Ensure that the encrypted collection is created
        st.success("Connected. Encrypted collection is ready.")

    except Exception as e:
        st.error(f"Setup failed: {e}")


if "enc_client" in st.session_state and "plain_client" in st.session_state:
    tab1, tab2, tab3 = st.tabs(['Insert', 'DB View', 'Find and Query'])
    c1, c2 = st.columns([1,1])

    with tab1:
        st.subheader("➕ Insert Patient")
        with st.form("insert_form", clear_on_submit=True):
            patient_name = st.text_input("Patient Name", "John Doe")
            age = st.number_input('Age', min_value=0, step=1, max_value=120, value=25)
            ssn = st.text_input("SSN (equality encrypted)", "987-65-4321")
            billing_type = st.text_input("Billing Type", "Visa")
            billing_number = st.text_input("Billing Number", "411111111111")
            bill_amount = st.number_input("Bill Amount", min_value=0.0, step=100.0, value=1500.0)
            diagnosis_notes = st.text_input('Diagnosis Notes', '...')
            submitted = st.form_submit_button("Insert")

            if submitted:
                try:
                    doc = {
                        "patientName": patient_name,
                        "age": age,
                        "patientRecord": {
                            "ssn": ssn,
                            "billing": {
                                "type": billing_type, 
                                "number": billing_number
                            },
                            "billAmount": bill_amount,
                            "diagnosisNotes": diagnosis_notes
                        },
                    }
                    coll = st.session_state.enc_client[st.session_state.db_name][st.session_state.coll_name]
                    res = coll.insert_one(doc)
                    st.success(f"Inserted _id={res.inserted_id}")
                except Exception as e:
                    st.error(f"Insert failed: {e}")

    with tab2:
        try:
            coll = st.session_state.enc_client[st.session_state.db_name][st.session_state.coll_name]
            doc = coll.find_one()

            coll_p = st.session_state.plain_client[st.session_state.db_name][st.session_state.coll_name]
            # Using plain client, we can't query encrypted fields 
            doc_p = coll_p.find_one()
            if doc and doc_p:
                st.json(doc)
                st.json(doc_p)
            else:
                st.info("No document found.")
        except Exception as e:
            st.error(f"Find failed: {e}")


    with tab3:
        st.subheader("🔎 Find by SSN (QE equality)")
        with st.form("find_form"):
            q_ssn = st.text_input("SSN to search", "987-65-4321")
            go = st.form_submit_button("Search")
            if go:
                try:
                    coll = st.session_state.enc_client[st.session_state.db_name][st.session_state.coll_name]
                    doc = coll.find_one({ "patientRecord.ssn": q_ssn })
                    if doc:
                        st.json(doc)
                    else:
                        st.info("No document found.")
                except Exception as e:
                    st.error(f"Find failed: {e}")

        st.subheader("🔎 Find by billing amount (QE Range)")
        with st.form("range_form"):
            billing_amount = st.slider("Billing to search", min_value=0.0, max_value=10000.0, value=(100.0, 5000.0))
            go = st.form_submit_button("Search")
            if go:
                try:
                    coll = st.session_state.enc_client[st.session_state.db_name][st.session_state.coll_name]
                    doc = coll.find_one({ "patientRecord.billAmount": { "$gt": billing_amount[0], "$lt": billing_amount[1] } })
                    if doc:
                        st.json(doc)
                    else:
                        st.info("No document found.")
                except Exception as e:
                    st.error(f"Find failed: {e}")
                    
else:
    st.info("Configure connection in the sidebar and click **Connect & Prepare**.")