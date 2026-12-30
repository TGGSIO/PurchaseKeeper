//! Classeur Excel protégé par un mot de passe : Excel le demande à l'ouverture (chiffrement « Agile », AES-256 et SHA-512).

use crate::erreur::{Erreur, R};
use crate::securite::hasard;
use aes::cipher::{block_padding::NoPadding, BlockModeEncrypt, KeyIvInit};
use base64::{engine::general_purpose::STANDARD as B64, Engine};
use hmac::{Hmac, KeyInit, Mac};
use sha2::{Digest, Sha512};
use std::io::{Cursor, Write};

const TOURS: u32 = 100_000;

fn sha(parties: &[&[u8]]) -> [u8; 64] {
    let mut h = Sha512::new();
    parties.iter().for_each(|p| h.update(p));
    h.finalize().into()
}
/// AES-256 en mode CBC ; la fin est complétée par des zéros.
fn chiffrer(cle: &[u8], iv: &[u8], donnees: &[u8]) -> Vec<u8> {
    let mut d = donnees.to_vec();
    d.resize(donnees.len().div_ceil(16) * 16, 0);
    cbc::Encryptor::<aes::Aes256>::new_from_slices(cle, &iv[..16]).expect("clé de 32 octets").encrypt_padded_vec::<NoPadding>(&d)
}
/// Texte précédé de sa longueur, complété à 4 octets.
fn lp(t: &str) -> Vec<u8> {
    let u: Vec<u8> = t.encode_utf16().flat_map(u16::to_le_bytes).collect();
    let mut v = (u.len() as u32).to_le_bytes().to_vec();
    v.extend(&u);
    v.resize(v.len().div_ceil(4) * 4, 0);
    v
}
fn n(x: u32) -> [u8; 4] {
    x.to_le_bytes()
}

pub fn proteger(classeur: &[u8], mot_de_passe: &str) -> R<Vec<u8>> {
    let (sel_cle, sel_mdp, verif, cle, cle_hmac) = (hasard::<16>(), hasard::<16>(), hasard::<16>(), hasard::<32>(), hasard::<64>());
    let utf16: Vec<u8> = mot_de_passe.encode_utf16().flat_map(u16::to_le_bytes).collect();
    let mut h = sha(&[&sel_mdp, &utf16]);
    for i in 0..TOURS {
        h = sha(&[&n(i), &h]);
    }
    let par_mdp = |bloc: [u8; 8], donnees: &[u8]| B64.encode(chiffrer(&sha(&[&h, &bloc])[..32], &sel_mdp, donnees));
    let mut paquet = (classeur.len() as u64).to_le_bytes().to_vec();
    for (i, segment) in classeur.chunks(4096).enumerate() {
        paquet.extend(chiffrer(&cle, &sha(&[&sel_cle, &n(i as u32)]), segment));
    }
    let mut mac = Hmac::<Sha512>::new_from_slice(&cle_hmac).map_err(|e| Erreur::autre(e.to_string()))?;
    mac.update(&paquet);
    let sceau = mac.finalize().into_bytes();
    let par_cle = |bloc: [u8; 8], donnees: &[u8]| B64.encode(chiffrer(&cle, &sha(&[&sel_cle, &bloc]), donnees));
    let algo = r#"saltSize="16" blockSize="16" keyBits="256" hashSize="64" cipherAlgorithm="AES" cipherChaining="ChainingModeCBC" hashAlgorithm="SHA512""#;
    let xml = format!(r#"<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<encryption xmlns="http://schemas.microsoft.com/office/2006/encryption" xmlns:p="http://schemas.microsoft.com/office/2006/keyEncryptor/password" xmlns:c="http://schemas.microsoft.com/office/2006/keyEncryptor/certificate"><keyData {algo} saltValue="{}"/><dataIntegrity encryptedHmacKey="{}" encryptedHmacValue="{}"/><keyEncryptors><keyEncryptor uri="http://schemas.microsoft.com/office/2006/keyEncryptor/password"><p:encryptedKey spinCount="{TOURS}" {algo} saltValue="{}" encryptedVerifierHashInput="{}" encryptedVerifierHashValue="{}" encryptedKeyValue="{}"/></keyEncryptor></keyEncryptors></encryption>"#,
        B64.encode(sel_cle), par_cle([0x5f, 0xb2, 0xad, 0x01, 0x0c, 0xb9, 0xe1, 0xf6], &cle_hmac), par_cle([0xa0, 0x67, 0x7f, 0x02, 0xb2, 0x2c, 0x84, 0x33], &sceau), B64.encode(sel_mdp),
        par_mdp([0xfe, 0xa7, 0xd2, 0x76, 0x3b, 0x4b, 0x9e, 0x79], &verif), par_mdp([0xd7, 0xaa, 0x0f, 0x6d, 0x30, 0x61, 0x34, 0x4e], &sha(&[&verif])), par_mdp([0x14, 0x6e, 0x0b, 0xe7, 0xab, 0xac, 0xd0, 0xd6], &cle));
    let mut infos = vec![4, 0, 4, 0, 0x40, 0, 0, 0];
    infos.extend(xml.as_bytes());

    let versions = [n(1), n(1), n(1)].concat();
    let reference = [n(1).to_vec(), n(0).to_vec(), lp("EncryptedPackage"), lp("StrongEncryptionDataSpace")].concat();
    let id = lp("{FF9A3F03-56EF-4613-BDD5-5A41C1D07246}");
    let mut c = cfb::CompoundFile::create(Cursor::new(vec![]))?;
    for d in ["/\u{6}DataSpaces", "/\u{6}DataSpaces/DataSpaceInfo", "/\u{6}DataSpaces/TransformInfo", "/\u{6}DataSpaces/TransformInfo/StrongEncryptionTransform"] {
        c.create_storage(d)?;
    }
    for (nom, contenu) in [
        ("/\u{6}DataSpaces/Version", [lp("Microsoft.Container.DataSpaces"), versions.clone()].concat()),
        ("/\u{6}DataSpaces/DataSpaceMap", [n(8).to_vec(), n(1).to_vec(), n(reference.len() as u32 + 4).to_vec(), reference].concat()),
        ("/\u{6}DataSpaces/DataSpaceInfo/StrongEncryptionDataSpace", [n(8).to_vec(), n(1).to_vec(), lp("StrongEncryptionTransform")].concat()),
        ("/\u{6}DataSpaces/TransformInfo/StrongEncryptionTransform/\u{6}Primary", [n(id.len() as u32 + 8).to_vec(), n(1).to_vec(), id, lp("Microsoft.Container.EncryptionTransform"), versions, vec![0; 12], n(4).to_vec()].concat()),
        ("/EncryptionInfo", infos), ("/EncryptedPackage", paquet),
    ] {
        c.create_stream(nom)?.write_all(&contenu)?;
    }
    c.flush()?;
    Ok(c.into_inner().into_inner())
}
