# Queryable Encryption - Demo with Streamlit applicaton

## Introduction

Queryable Encryption gives you the ability to perform the following tasks:
- Encrypt sensitive data fields from the client-side.
- Store sensitive data fields as fully randomized encrypted data on the database server-side.
- Run expressive queries on the encrypted data.

These tasks are all completed without the server having knowledge of the data it's processing (non-encrypted clients cannot query the encrypted fields).

Sensitive data is encrypted throughout its lifecycle - in-transit, at-rest, in-use, in logs, and backups - and only ever decrypted on the client-side, since only you have access to the encryption keys.

Queryable Encryption introduces an industry-first fast, searchable encryption scheme developed by the pioneers in encrypted search. The feature supports equality and range searches, with additional query types such as prefix, suffix, and substring planned for future releases.

You can set up Queryable Encryption using the following mechanisms:
- Automatic Encryption: Enables you to perform encrypted read and write operations without having to add explicit calls to encrypt and decrypt fields.
- Explicit Encryption: Enables you to perform encrypted read and write operations through your MongoDB driver's encryption library. You must specify the logic for encryption with this library throughout your application.

## Installation and setup

Prerequisites : Atlas Cluster or a MongoDB Enterprise instance.

1. Install a compatible driver and its dependencies. Here we are using Python and `PyMongo 4.15.0` (> 4.4) and `pymongocrypt 1.16` (> 1.6)
2. Install a Query Analysis Component : MongoDB uses the Automatic Encryption Library (recommended) or the `mongocryptd`executable process to translate the queries into encrypted queries, and to encrypt/decrypt data 
[Link to install](https://www.mongodb.com/docs/manual/core/queryable-encryption/install-library/#procedure)
3. Create a Customer Master Key in the KMS of your choice : A CMK is the top-level key, that encrypts the DEK (Data Encryption Keys) which in turn encrypt the fields in your documents. Without access to this CMK, the client cannot decrypt the associated DEKs. **This is the most sensitive key in Queryable Encryption. If it's compromised, all encrypted data can be decrypted.**
    - For this application, I created and stored my CMK in AWS KMS. The procedure can be found [here](https://www.mongodb.com/docs/manual/core/queryable-encryption/qe-create-cmk/#procedure).
    - Local key can be generated for **testing** : 
    ```sh 
    head -c 96 /dev/urandom > customer-master-key.txt
    ```
4. Setup the application.
    - First, create a `.env` file with the following variables (check .env.sample for an example): 
        - `kms_provider_name` - The KMS used to store the CMK
        - `uri` - The MongoDB deployment connection URI.
        - `key_vault_database_name` - The MongoDB database where the DEKs will be stored. Set this to `"encryption"`.
        - `key_vault_collection_name` - The MongoDB collection where the DEKs will be stored. Set this to `"__keyVault"`.
        - `key_vault_namespace` - The namespace in MongoDB where the DEKs will be stored. Aggregation of `key_vault_database_name` and `key_vault_collection_name`, separated by a period.
        - `encrypted_database_name` - The MongoDB database where your **encrypted** data will be stored. 
        - `encrypted_collection_name` - The MongoDB collection where your **encrypted** data will be stored.
        - `lib_shared_path` - The path to the Query Analysis Component. Must be an absolute path to the `.dylib` file (MacOS). It can lead to bugs when not setup properly in the AutoEncryptionOptions object, so be careful when instanciating it.
    - Create a .venv and install the requirements
    - Review `helpers.py` to change the `kms_provider_credentials`, `cmk_provider_credentials` and automatic encryption options.
    - Create the encrypted client to create an encrypted collection (do it once if using when several applications).
    - Start building your application using this client ! 

### Behind the scenes - Worklow

Queryable Encryption enables a client application to encrypt data before transporting it over the network using fully randomized encryption, while maintaining queryability. Sensitive data is transparently encrypted and decrypted by the client and only communicated to and from the server in encrypted form.

The diagram below shows the process and architecture of how Queryable Encryption is used in our environment : 

![worklow](QueryableEncryption.png)