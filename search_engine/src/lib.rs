use pyo3::prelude::*;
use std::fs;

use std::time::Instant;
use regex;
use regex_automata::meta::Regex;
use aho_corasick::AhoCorasick;
use fst::{Map, MapBuilder};
use pyo3::exceptions::PyValueError;


/// ==========================================================
///  SECTION 1 — FileCache (cached search logic)
/// ==========================================================

fn exact_search_in_memory(content: &str, query: &str) -> bool {
    content
        .lines()
        .any(|line| line.trim_end_matches(|c| c == '\r' || c == '\n') == query)
}

#[pyclass]
pub struct FileCache {
    content: String,
    fst_map: Option<Map<Vec<u8>>>,
}

#[pymethods]
impl FileCache {
    #[new]
    fn new(file_path: &str) -> PyResult<Self> {
        let content = fs::read_to_string(file_path)
            .map_err(|e| PyValueError::new_err(format!("Failed to read file: {}", e)))?;
        Ok(FileCache {
            content,
            fst_map: None,
        })
    }

    fn grep_searcher_search(&self, query: &str) -> PyResult<(bool, f64)> {
        let start = Instant::now();
        let found = exact_search_in_memory(&self.content, query);
        Ok((found, start.elapsed().as_secs_f64() * 1000.0))
    }

    fn regex_automata_search(&self, query: &str) -> PyResult<(bool, f64)> {
        let start = Instant::now();
        let re = Regex::new(&format!("^{}$", regex::escape(query)))
            .map_err(|e| PyValueError::new_err(format!("Regex error: {}", e)))?;
        let found = self.content.lines().any(|line| re.is_match(line));
        Ok((found, start.elapsed().as_secs_f64() * 1000.0))
    }

    fn aho_corasick_search(&self, query: &str) -> PyResult<(bool, f64)> {
        let start_time = Instant::now();
        let ac = AhoCorasick::new([query])
            .map_err(|e| PyValueError::new_err(format!("AhoCorasick error: {}", e)))?;
        let found = self.content.lines().any(|line| {
            ac.find(line)
                .map_or(false, |m| &line[m.start()..m.end()] == line)
        });
        Ok((found, start_time.elapsed().as_secs_f64() * 1000.0))
    }

    fn build_fst(&mut self) -> PyResult<()> {
    // Split by lines instead of whitespace
    let mut words: Vec<&str> = self.content.lines().map(|line| line.trim()).collect();
    words.sort();
    words.dedup();

    let mut builder = MapBuilder::memory();
    for (i, w) in words.iter().enumerate() {
        builder
            .insert(w, i as u64)
            .map_err(|e| PyValueError::new_err(format!("FST insert error: {}", e)))?;
    }

    let bytes = builder
        .into_inner()
        .map_err(|e| PyValueError::new_err(format!("FST build error: {}", e)))?;
    let map = Map::new(bytes)
        .map_err(|e| PyValueError::new_err(format!("FST map creation error: {}", e)))?;

    self.fst_map = Some(map);
    Ok(())
}

    fn fst_search(&self, query: &str) -> PyResult<(bool, f64)> {
        let start = Instant::now();
        let map = self
            .fst_map
            .as_ref()
            .ok_or_else(|| PyValueError::new_err("FST not built. Call build_fst() first."))?;
        Ok((map.get(query).is_some(), start.elapsed().as_secs_f64() * 1000.0))
    }

    fn ripgrep_search(&self, query: &str) -> PyResult<(bool, f64)> {
        let start = Instant::now();
        let query = query.trim_end_matches(|c| c == '\r' || c == '\n');
        let found = self
            .content
            .lines()
            .any(|line| line.trim_end_matches(|c| c == '\r' || c == '\n') == query);
        Ok((found, start.elapsed().as_secs_f64() * 1000.0))
    }

    fn ugrep_search(&self, query: &str) -> PyResult<(bool, f64)> {
        let start = Instant::now();
        let query = query.trim_end_matches(|c| c == '\r' || c == '\n');
        let found = self
            .content
            .lines()
            .any(|line| line.trim_end_matches(|c| c == '\r' || c == '\n') == query);
        Ok((found, start.elapsed().as_secs_f64() * 1000.0))
    }
}


/// ==========================================================
///  SECTION 2 — RereadFileSearch (reread mode logic)
/// ==========================================================

#[pyclass]
pub struct RereadFileSearch {
    file_path: String,
    content: String,
    fst_map: Option<Map<Vec<u8>>>,
}

#[pymethods]
impl RereadFileSearch {
    /// Create a new reread-based search instance
    #[new]
    fn new(file_path: String) -> PyResult<Self> {
        let content = std::fs::read_to_string(&file_path)
            .map_err(|e| PyValueError::new_err(format!("Failed to read file: {}", e)))?;
        Ok(RereadFileSearch {
            file_path,
            content,
            fst_map: None,
        })
    }



    fn refresh(&mut self) -> PyResult<()> {
        match std::fs::read_to_string(&self.file_path) {
            Ok(new_content) => {
                self.content = new_content;
                // If you want to rebuild FST automatically when content changes:
                // self.build_fst()?;
                Ok(())
            }
            Err(e) => Err(PyValueError::new_err(format!("Failed to refresh file: {}", e))),
        }
    }

    /// Grep-style in-memory search
    fn grep_searcher_search(&self, query: &str) -> PyResult<(bool, f64)> {
        let start = Instant::now();
        let found = self
            .content
            .lines()
            .any(|line| line.trim_end_matches(['\r', '\n']) == query.trim_end_matches(['\r', '\n']));
        Ok((found, start.elapsed().as_secs_f64() * 1000.0))
    }

    /// Regex automata search (matches entire line)
    fn regex_automata_search(&self, query: &str) -> PyResult<(bool, f64)> {
        let start = Instant::now();
        let re = Regex::new(&format!("^{}$", regex::escape(query)))
            .map_err(|e| PyValueError::new_err(format!("Regex error: {}", e)))?;
        let found = self.content.lines().any(|line| re.is_match(line));
        Ok((found, start.elapsed().as_secs_f64() * 1000.0))
    }

    /// Aho-Corasick automaton search (exact match per line)
    fn aho_corasick_search(&self, query: &str) -> PyResult<(bool, f64)> {
        let start_time = Instant::now();
        let ac = AhoCorasick::new([query])
            .map_err(|e| PyValueError::new_err(format!("AhoCorasick error: {}", e)))?;
        let found = self.content.lines().any(|line| {
            ac.find(line)
                .map_or(false, |m| &line[m.start()..m.end()] == line)
        });
        Ok((found, start_time.elapsed().as_secs_f64() * 1000.0))
    }

    /// Build an FST index (used by fst_search)
    fn build_fst(&mut self) -> PyResult<()> {
    // Split by lines to keep phrases like "grape juice" intact
    let mut words: Vec<&str> = self.content.lines().map(|line| line.trim()).collect();
    words.sort();
    words.dedup();

    let mut builder = MapBuilder::memory();
    for (i, w) in words.iter().enumerate() {
        builder
            .insert(w, i as u64)
            .map_err(|e| PyValueError::new_err(format!("FST insert error: {}", e)))?;
    }

    let bytes = builder
        .into_inner()
        .map_err(|e| PyValueError::new_err(format!("FST build error: {}", e)))?;
    let map = Map::new(bytes)
        .map_err(|e| PyValueError::new_err(format!("FST map creation error: {}", e)))?;

    self.fst_map = Some(map);
    Ok(())
}

    /// Search for query using built FST map
    fn fst_search(&self, query: &str) -> PyResult<(bool, f64)> {
        let start = Instant::now();
        let map = self
            .fst_map
            .as_ref()
            .ok_or_else(|| PyValueError::new_err("FST not built. Call build_fst() first."))?;
        Ok((map.get(query).is_some(), start.elapsed().as_secs_f64() * 1000.0))
    }

    /// Simulated ripgrep search (trimmed equality check)
    fn ripgrep_search(&self, query: &str) -> PyResult<(bool, f64)> {
        let start = Instant::now();
        let query = query.trim_end_matches(['\r', '\n']);
        let found = self
            .content
            .lines()
            .any(|line| line.trim_end_matches(['\r', '\n']) == query);
        Ok((found, start.elapsed().as_secs_f64() * 1000.0))
    }

    /// Simulated ugrep search (trimmed equality check)
    fn ugrep_search(&self, query: &str) -> PyResult<(bool, f64)> {
        let start = Instant::now();
        let query = query.trim_end_matches(['\r', '\n']);
        let found = self
            .content
            .lines()
            .any(|line| line.trim_end_matches(['\r', '\n']) == query);
        Ok((found, start.elapsed().as_secs_f64() * 1000.0))
    }
}


/// ==========================================================
///  REGISTER BOTH CLASSES TO PYTHON
/// ==========================================================

#[pymodule]
fn search_engine(_py: Python, m: &Bound<PyModule>) -> PyResult<()> {
    m.add_class::<FileCache>()?;
    m.add_class::<RereadFileSearch>()?;
    Ok(())
}
