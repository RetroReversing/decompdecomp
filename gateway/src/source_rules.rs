//! `decompnet/source_rules.py` and the ways `inline_asm.py` reads C: which `#include`s and attributes untrusted C
//! may not have. Both are held to tests/fixtures/source_rules.json: change them together.

use regex::Regex;
use std::sync::LazyLock;

fn regex(pattern: &str) -> Regex {
    Regex::new(pattern).unwrap()
}

static TOKENS: LazyLock<[Regex; 3]> = LazyLock::new(|| {
    let comment = r"//[^\n]*|/\*.*?\*/";
    [
        r#""(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'"#,
        r#""(?:\\.|[^"\\\n])*"|'(?:\\.|[^'\\\n])*'"#,
        r#""(?:\\.|[^"\\\n])*"?|'(?:\\.|[^'\\\n])*'?"#,
    ]
    .map(|strings| regex(&format!("(?s){comment}|{strings}")))
});
static C89: LazyLock<Regex> = LazyLock::new(|| regex(r#"(?s)/\*.*?\*/|"(?:\\.|[^"\\\n])*""#));
static TRIGRAPH: LazyLock<Regex> = LazyLock::new(|| regex(r"\?\?[=/<>()'!\-]"));
static SPLICE: LazyLock<Regex> = LazyLock::new(|| regex(r"\\\r?\n"));
static LOOSE_SPLICE: LazyLock<Regex> = LazyLock::new(|| regex(r"\\[ \t]+\r?\n"));
static DIRECTIVE: LazyLock<Regex> = LazyLock::new(|| {
    regex(r"(?m)^\x{feff}?[ \t\x0c\x0b\x00]*#[ \t\x0c\x0b\x00]*(?:include_next|include|import|embed)((?:[^\w$\n][^\n]*)?)$")
});
static PROBE: LazyLock<Regex> = LazyLock::new(|| regex(r"\b__has_(?:include|include_next|embed)\b"));
pub static PLACEMENT: &str = r"\b(?:__attribute__|__attribute|__declspec)\s*\(\s*\(?(?:[^()]|\((?:[^()]|\([^()]*\))*\))*?\b(?:__)?(?:naked|section|allocate)(?:__)?\b|\[\[[^\]]*?\b(?:__)?(?:naked|section)(?:__)?\b";

/// `source` as compilers join its lines and read its trigraphs.
fn variants(source: &str) -> Vec<String> {
    let mut texts = vec![source.to_string()];
    if source.contains("??") {
        let read = TRIGRAPH.replace_all(source, |m: &regex::Captures| {
            match &m[0][2..] {
                "=" => "#",
                "/" => "\\",
                "<" => "{",
                ">" => "}",
                "(" => "[",
                ")" => "]",
                "'" => "^",
                "!" => "|",
                _ => "~",
            }
            .to_string()
        });
        texts.push(read.into_owned());
    }
    let joined: Vec<String> = texts
        .iter()
        .filter(|text| LOOSE_SPLICE.is_match(text))
        .map(|text| LOOSE_SPLICE.replace_all(text, "").into_owned())
        .collect();
    texts.extend(joined);
    texts.iter().map(|text| SPLICE.replace_all(text, "").into_owned()).collect()
}

fn blank(text: &str, token: &Regex, strings: bool) -> String {
    token
        .replace_all(text, |m: &regex::Captures| {
            if !strings && m[0].starts_with(['"', '\'']) {
                m[0].to_string()
            } else {
                " ".repeat(m[0].len())
            }
        })
        .replace("%:%:", "##  ")
        .replace("%:", "# ")
}

/// The ways a compiler may read `source`, comments and strings blanked.
pub fn blanked(source: &str) -> Vec<String> {
    let mut out = Vec::new();
    for text in variants(source) {
        out.extend(TOKENS.iter().map(|token| blank(&text, token, true)));
    }
    out
}

fn outside(path: &str) -> bool {
    let path = path.replace('\\', "/");
    path.starts_with('/')
        || path.starts_with('~')
        || (path.len() > 1 && path.as_bytes()[0].is_ascii_alphabetic() && path.as_bytes()[1] == b':')
        || path.split('/').any(|part| part == "..")
}

/// Why `source`, a submitted function, has an include it may not have (`source_rules.problems`).
pub fn include_problem(source: &str) -> Option<&'static str> {
    if !["include", "import", "embed", "\\", "??"].iter().any(|mark| source.contains(mark)) {
        return None;
    }
    let mut texts = vec![source.replace('\r', "\n")];
    for text in variants(&source.replace("\r\n", "\n").replace('\r', "\n")) {
        texts.extend(TOKENS.iter().map(|token| blank(&text, token, false)));
        if text.contains("//*") {
            texts.push(blank(&text, &C89, false));
        }
    }
    for text in &texts {
        for found in DIRECTIVE.captures_iter(text) {
            let operand = found[1].trim();
            let mut parts = operand.splitn(3, '"');
            match (parts.next(), parts.next(), parts.next()) {
                (Some(""), Some(path), Some(_)) if !path.contains('\n') => {
                    if outside(path) {
                        return Some("include path not allowed");
                    }
                }
                _ if operand.starts_with('<') && operand.contains('>') => {
                    return Some("system includes are not allowed; everything you need is in context.h")
                }
                _ => return Some("an include must name a file in quotes, written out (no macro)"),
            }
        }
        if PROBE.is_match(text) {
            return Some("__has_include is not allowed");
        }
    }
    None
}

#[cfg(test)]
mod tests {
    use crate::deep_judge::check_source;

    #[test]
    fn the_shared_cases() {
        let cases: serde_json::Value =
            serde_json::from_str(include_str!("../../tests/fixtures/source_rules.json")).unwrap();
        for (name, source) in cases["refused"].as_object().unwrap() {
            assert!(check_source(source.as_str().unwrap(), 10_000).is_err(), "{name} was accepted");
        }
        for (name, source) in cases["accepted"].as_object().unwrap() {
            assert_eq!(check_source(source.as_str().unwrap(), 10_000), Ok(()), "{name}");
        }
    }
}
