//! Compile le pont vers MuPDF, met la page (web/) dans le programme, puis lui donne son icône et sa fiche Windows.

use std::fmt::Write;
use std::path::Path;
use std::process::Command;

fn fichiers(dossier: &Path, sortie: &mut Vec<String>) {
    for e in std::fs::read_dir(dossier).unwrap() {
        let p = e.unwrap().path();
        if p.is_dir() { fichiers(&p, sortie) } else { sortie.push(p.to_str().unwrap().replace('\\', "/")) }
    }
}
fn main() {
    for f in ["pont/pont.c", "langues", "web", "icone.ico", "build.rs"] {
        println!("cargo:rerun-if-changed={f}");
    }
    cc::Build::new().file("pont/pont.c").include("pont/include").warnings(false).flag("-Wno-attributes").compile("pont");

    let racine = std::env::var("CARGO_MANIFEST_DIR").unwrap().replace('\\', "/");
    let out = std::env::var("OUT_DIR").unwrap();
    let mut liste = vec![];
    fichiers(Path::new(&format!("{racine}/web")), &mut liste);
    liste.sort();
    let mut code = String::from("pub static PAGES: &[(&str, &[u8])] = &[\n");
    for f in liste {
        writeln!(code, "({:?}, include_bytes!({f:?})),", &f[racine.len() + 5..]).unwrap();
    }
    std::fs::write(format!("{out}/pages.rs"), code + "];\n").unwrap();

    // windres ne supporte pas les espaces dans les chemins : tout est préparé dans son dossier de travail
    let v = std::env::var("CARGO_PKG_VERSION").unwrap();
    let nombres = v.replace('.', ",") + ",0";
    std::fs::copy("icone.ico", format!("{out}/app.ico")).unwrap();
    std::fs::write(format!("{out}/app.manifest"), MANIFESTE).unwrap();
    let textes: String = [("ProductName", "PurchaseKeeper"), ("FileDescription", "PurchaseKeeper"), ("CompanyName", "TGGSIO"), ("LegalCopyright", "TGGSIO"), ("OriginalFilename", "PurchaseKeeper.exe"), ("ProductVersion", &v), ("FileVersion", &v)]
        .iter().map(|(k, x)| format!("VALUE \"{k}\", \"{x}\"\n")).collect();
    std::fs::write(format!("{out}/app.rc"), format!("1 ICON \"app.ico\"\n1 24 \"app.manifest\"\n1 VERSIONINFO\nFILEVERSION {nombres}\nPRODUCTVERSION {nombres}\nFILEOS 0x40004\nFILETYPE 1\nBEGIN\nBLOCK \"StringFileInfo\"\nBEGIN\nBLOCK \"040c04b0\"\nBEGIN\n{textes}END\nEND\nBLOCK \"VarFileInfo\"\nBEGIN\nVALUE \"Translation\", 0x40c, 1200\nEND\nEND\n")).unwrap();
    let lancer = |outil: &str, args: &[&str]| assert!(Command::new(outil).args(args).current_dir(&out).status().unwrap().success());
    lancer("windres", &["-O", "coff", "app.rc", "app.o"]);
    // gcc ajoute toujours son propre « default-manifest.o », qui doublerait le nôtre : on lui en donne un vide
    std::fs::write(format!("{out}/vide.s"), "").unwrap();
    lancer("as", &["-o", "default-manifest.o", "vide.s"]);
    println!("cargo:rustc-link-arg-bins=-B{}", out.replace('\\', "/"));
    println!("cargo:rustc-link-arg-bins={out}/app.o");
}

const MANIFESTE: &str = r#"<assembly xmlns="urn:schemas-microsoft-com:asm.v1" manifestVersion="1.0">
<dependency><dependentAssembly><assemblyIdentity type="win32" name="Microsoft.Windows.Common-Controls" version="6.0.0.0" processorArchitecture="*" publicKeyToken="6595b64144ccf1df" language="*"/></dependentAssembly></dependency>
<compatibility xmlns="urn:schemas-microsoft-com:compatibility.v1"><application><supportedOS Id="{8e0f7a12-bfb3-4fe8-b9a5-48fd50a15a9a}"/></application></compatibility>
<application xmlns="urn:schemas-microsoft-com:asm.v3"><windowsSettings><dpiAwareness xmlns="http://schemas.microsoft.com/SMI/2016/WindowsSettings">PerMonitorV2</dpiAwareness><longPathAware xmlns="http://schemas.microsoft.com/SMI/2016/WindowsSettings">true</longPathAware></windowsSettings></application>
<trustInfo xmlns="urn:schemas-microsoft-com:asm.v3"><security><requestedPrivileges><requestedExecutionLevel level="asInvoker" uiAccess="false"/></requestedPrivileges></security></trustInfo>
</assembly>"#;
