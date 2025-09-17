import os 
import base64
from dotenv import load_dotenv
from pymongo import MongoClient
from pymongo.encryption import ClientEncryption
from pymongo.encryption_options import AutoEncryptionOpts
from bson.codec_options import CodecOptions
from bson.binary import STANDARD
from typing import Dict

def build_kms_providers(provider: str, **kwargs) -> Dict:
    """Build the KMS credentials variable with the proper structure. For AWS, we need : 
    { 
        "aws": {
            "accessKeyId": "...",
            "secretAccessKey": "..."
            };
        "sessionToken": "..." # useful when we have a temporary role
    }

    For local key : 
    { 
        "local": { "key": "..." }
    }

    Args : 
    - local_key_path : path to the local master key

    Returns : 
    - KMS provider object
    """
    if provider == "aws":
        aws_id = kwargs.get('aws_id', '')
        aws_secret = kwargs.get('aws_secret', '')
        aws_session = kwargs.get('aws_session', '')
        if not aws_id or not aws_secret:
            raise RuntimeError("AWS Access Key ID and Secret Access Key are required.")
        kms = {
            "aws": {
                "accessKeyId": aws_id.strip(), 
                "secretAccessKey": aws_secret.strip()
            }
        }
        if aws_session.strip():
            kms["aws"]["sessionToken"] = aws_session.strip()
        return kms
    elif provider == "local":
        local_key_path = kwargs.get('local_key_path')
        if not local_key_path:
            raise RuntimeError("Provide a 96-byte local master key (base64).")

        with open(local_key_path, "rb") as f:
            key = f.read()

        return {
            "local": { "key": key }
        }
    else:
        raise RuntimeError("Unsupported KMS provider. Use 'aws' or 'local'.")

def get_clients(kms_providers: Dict, key_vault_namespace: str):
    """Instanciates the encrypted and plain clients to highlight the encryption effect.

    Args : 
    - uri : MongoDB deployment connection URI
    - key_vault_ns : MongoDB namespace where the DEKs are stored
    - kms_providers : 
    """
    enc_opts = AutoEncryptionOpts(
        kms_providers=kms_providers,
        key_vault_namespace=key_vault_namespace
    )
    uri = os.getenv('MONGODB_URI')
    encrypted_client = MongoClient(uri, auto_encryption_opts=enc_opts)
    plain_client = MongoClient(uri)
    return encrypted_client, plain_client


def ensure_encrypted_collection(client: MongoClient, db_name: str, coll_name: str, key_vault_ns: str,
                                provider: str, cmk: Dict, kms_providers: Dict):
    db = client[db_name]
    if coll_name in db.list_collection_names():
        return 
    encrypted_fields_map = {
        "fields": [
            { 
                "path": "patientRecord.ssn", 
                "bsonType": "string", 
                "queries": [{"queryType": "equality"}] 
            },
            { 
                "path": "patientRecord.billing", 
                "bsonType": "object"
            },
            { 
                "path": "patientRecord.billAmount", 
                "bsonType": "double", 
                "queries": [{ "queryType": "range",
                              "min": 0.0,
                              "max": 10000.0,
                              "precision": 1 }],
            }
        ]
    }
    ce = ClientEncryption(
        kms_providers=kms_providers,
        key_vault_namespace=key_vault_ns,
        key_vault_client=client,
        codec_options=CodecOptions(uuid_representation=STANDARD)
    )
    ce.create_encrypted_collection(db, coll_name, encrypted_fields_map, provider, cmk)