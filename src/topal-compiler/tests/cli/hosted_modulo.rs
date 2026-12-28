#[cfg(all(target_os = "linux", target_arch = "x86_64"))]
#[test]
fn hosted_modulo_preserves_euclidean_boundaries() {
    use std::fmt::Write as _;

    // TOPAL-COMPILER-EXACT-001, TOPAL-NUM-INT-MODULO-001,
    // TOPAL-NUM-INT-QUOTIENT-MODULO-001
    let directory = temporary("hosted-modulo");
    let source = directory.join("remainder.t");
    let max = i128::from(u64::MAX);
    let base = 1_i128 << 32;
    let cases = [
        (0, 7),
        (1, 1),
        (base - 1, 256),
        (base, base - 1),
        (base + 1, base),
        (max, 1),
        (max, 256),
        (max, base),
        (max, max),
        (max, max - 1),
        (max - 1, max),
        (max + 1, 7),
        (max + 1, 1),
        (max, max + 1),
        (max * 3, max + 1),
        (-17, 5),
        (17, -5),
        (-17, -5),
        (-max, 256),
        (max, -256),
    ];
    let mut text = String::from("use language (version is v0.1)\n");
    let mut calls = Vec::new();
    let mut expected = Vec::new();
    for (index, (left, right)) in cases.into_iter().enumerate() {
        // Keep the divisor evident and take the dividend as a parameter.
        writeln!(text, "part{index} is fn (x : Int) -> Int\n  x % ({right})").unwrap();
        calls.push(format!("part{index} ({left})"));
        expected.push(left.rem_euclid(right).to_string());
        writeln!(
            text,
            "pair{index} is fn (x : Int) -> (Int, Int)\n  x /% ({right})"
        )
        .unwrap();
        calls.push(format!("pair{index} ({left})"));
        expected.push(format!(
            "({}, {})",
            left.div_euclid(right),
            left.rem_euclid(right)
        ));
    }
    writeln!(text, "({})", calls.join(", ")).unwrap();
    fs::write(&source, &text).unwrap();
    let digest = format!("{:x}", Sha256::digest(text.as_bytes()));
    let answer = format!("({})\n", expected.join(", "));
    for level in [0, 2] {
        let output = directory.join(format!("result-O{level}"));
        let built = run(topalc()
            .arg(format!("-O{level}"))
            .arg("-o")
            .arg(&output)
            .arg(&source));
        assert!(
            built.status.success(),
            "{}",
            String::from_utf8_lossy(&built.stderr)
        );
        let metadata =
            NativeArtifactMetadata::decode(&fs::read(metadata_path(&output)).unwrap()).unwrap();
        assert_eq!(metadata.target_triple, "x86_64-unknown-linux-gnu");
        assert_eq!(metadata.source_sha256, digest);
        assert!(metadata.dependencies.is_empty());
        assert_eq!(metadata.optimization, level);
        metadata
            .validate_slice("executable", &fs::read(&output).unwrap())
            .unwrap();
        let result = run(&mut Command::new(&output));
        assert!(result.status.success());
        assert!(result.stderr.is_empty());
        assert_eq!(result.stdout, answer.as_bytes());
    }
}
