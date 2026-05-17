"""Local sequence analysis tools using BioPython.

These tools run entirely on the user's machine without API calls.
"""

from biological_code.exceptions import ToolError
from biological_code.tools.registry import bio_tool


@bio_tool(
    name="parse_fasta",
    description="Parse a FASTA format sequence string and return basic statistics.",
    agent="bioinfo",
)
def parse_fasta(sequence: str) -> dict:
    """Parse FASTA sequence and return stats.

    Args:
        sequence: Raw sequence string (with or without FASTA header).

    Returns:
        Dict with length, gc_content, and header info.
    """
    lines = sequence.strip().split("\n")
    header = ""
    seq_lines = []

    for line in lines:
        if line.startswith(">"):
            header = line[1:].strip()
        else:
            seq_lines.append(line.strip().upper())

    seq = "".join(seq_lines)
    length = len(seq)
    gc_count = seq.count("G") + seq.count("C")
    gc_content = (gc_count / length * 100) if length > 0 else 0

    return {
        "header": header or "unnamed",
        "length": length,
        "gc_content": round(gc_content, 2),
        "a_count": seq.count("A"),
        "t_count": seq.count("T"),
        "g_count": seq.count("G"),
        "c_count": seq.count("C"),
    }


@bio_tool(
    name="translate_dna",
    description="Translate a DNA sequence to protein using standard genetic code.",
    agent="bioinfo",
)
def translate_dna(
    sequence: str,
    table: int = 1,
    to_stop: bool = True,
) -> dict:
    """Translate DNA to protein.

    Args:
        sequence: DNA sequence string.
        table: NCBI translation table ID (default: 1 standard).
        to_stop: Stop at first stop codon.

    Returns:
        Dict with protein sequence and translation details.
    """
    from Bio.Seq import Seq

    seq = Seq(sequence.strip().upper())
    protein = seq.translate(table=table, to_stop=to_stop)

    return {
        "dna_length": len(sequence),
        "protein_length": len(protein),
        "protein_sequence": str(protein),
        "translation_table": table,
        "stop_codons": sequence.upper().count("TAA") + sequence.upper().count("TAG") + sequence.upper().count("TGA"),
    }


@bio_tool(
    name="reverse_complement",
    description="Return the reverse complement of a DNA sequence.",
    agent="bioinfo",
)
def reverse_complement(sequence: str) -> dict:
    """Compute reverse complement of a DNA sequence.

    Args:
        sequence: DNA sequence string.

    Returns:
        Dict with original and reverse complement sequences.
    """
    from Bio.Seq import Seq

    seq = Seq(sequence.strip().upper())
    rc = seq.reverse_complement()

    return {
        "original_length": len(seq),
        "original": str(seq),
        "reverse_complement": str(rc),
    }


@bio_tool(
    name="find_orfs",
    description="Find all open reading frames (ORFs) in a DNA sequence.",
    agent="bioinfo",
)
def find_orfs(sequence: str, min_length: int = 30) -> dict:
    """Find ORFs in a DNA sequence.

    Args:
        sequence: DNA sequence string.
        min_length: Minimum ORF length in nucleotides (default: 30).

    Returns:
        Dict with found ORFs in all 3 reading frames.
    """
    from Bio.Seq import Seq

    seq = Seq(sequence.strip().upper())
    orfs = []

    for frame in range(3):
        protein = seq[frame:].translate()
        aa_str = str(protein)

        start = 0
        while start < len(aa_str):
            # Find next M (start codon)
            m_pos = aa_str.find("M", start)
            if m_pos == -1:
                break

            # Find next * (stop codon)
            stop_pos = aa_str.find("*", m_pos)
            if stop_pos == -1:
                # ORF runs to end of sequence
                orf_aa = aa_str[m_pos:]
                orfs.append({
                    "frame": frame + 1,
                    "start_nuc": frame + m_pos * 3,
                    "end_nuc": frame + len(orf_aa) * 3 + m_pos * 3,
                    "length_aa": len(orf_aa),
                    "length_nuc": len(orf_aa) * 3,
                    "protein": orf_aa[:100] + ("..." if len(orf_aa) > 100 else ""),
                })
                break
            else:
                orf_aa = aa_str[m_pos:stop_pos]
                if len(orf_aa) * 3 >= min_length:
                    orfs.append({
                        "frame": frame + 1,
                        "start_nuc": frame + m_pos * 3,
                        "end_nuc": frame + (stop_pos + 1) * 3,
                        "length_aa": len(orf_aa),
                        "length_nuc": (stop_pos - m_pos + 1) * 3,
                        "protein": orf_aa[:100] + ("..." if len(orf_aa) > 100 else ""),
                    })
                start = stop_pos + 1

    # Sort by length descending
    orfs.sort(key=lambda x: x["length_aa"], reverse=True)

    return {
        "sequence_length": len(seq),
        "min_filter_nuc": min_length,
        "orf_count": len(orfs),
        "orfs": orfs[:10],
    }


@bio_tool(
    name="design_primers",
    description="Design PCR primers for a given DNA sequence using Primer3.",
    agent="experiment",
)
def design_primers(
    sequence: str,
    product_size_range: str = "150-300",
    num_primers: int = 5,
) -> dict:
    """Design PCR primers using Primer3.

    Args:
        sequence: Template DNA sequence.
        product_size_range: Target product size range (e.g., "150-300").
        num_primers: Number of primer pairs to return.

    Returns:
        Dict with primer pairs including sequences, Tm, GC%, and penalty.
    """
    try:
        import primer3
    except ImportError:
        raise ToolError(
            "design_primers",
            "primer3-py not installed. Run: pip install primer3-py",
        )

    seq = sequence.strip().upper()

    # Parse product size range
    try:
        range_parts = product_size_range.split("-")
        size_range = [(int(range_parts[0]), int(range_parts[1]))]
    except (ValueError, IndexError):
        size_range = [(150, 300)]

    # Design primers
    result = primer3.bindings.design_primers(
        {
            "SEQUENCE_ID": "target",
            "SEQUENCE_TEMPLATE": seq,
        },
        {
            "PRIMER_NUM_RETURN": num_primers,
            "PRIMER_PRODUCT_SIZE_RANGE": size_range,
            "PRIMER_OPT_TM": 60.0,
            "PRIMER_MIN_TM": 57.0,
            "PRIMER_MAX_TM": 63.0,
            "PRIMER_OPT_GC": 50.0,
            "PRIMER_MIN_GC": 20.0,
            "PRIMER_MAX_GC": 80.0,
            "PRIMER_MIN_SIZE": 18,
            "PRIMER_OPT_SIZE": 20,
            "PRIMER_MAX_SIZE": 25,
        },
    )

    primers = []
    for i in range(result.get("PRIMER_PAIR_NUM_RETURNED", 0)):
        primers.append({
            "pair_id": i + 1,
            "forward_seq": result.get(f"PRIMER_LEFT_{i}_SEQUENCE", ""),
            "reverse_seq": result.get(f"PRIMER_RIGHT_{i}_SEQUENCE", ""),
            "forward_tm": round(result.get(f"PRIMER_LEFT_{i}_TM", 0), 1),
            "reverse_tm": round(result.get(f"PRIMER_RIGHT_{i}_TM", 0), 1),
            "forward_gc": round(result.get(f"PRIMER_LEFT_{i}_GC_PERCENT", 0), 1),
            "reverse_gc": round(result.get(f"PRIMER_RIGHT_{i}_GC_PERCENT", 0), 1),
            "product_size": result.get(f"PRIMER_PAIR_{i}_PRODUCT_SIZE", 0),
            "penalty": round(result.get(f"PRIMER_PAIR_{i}_PENALTY", 0), 3),
        })

    return {
        "template_length": len(seq),
        "product_size_range": product_size_range,
        "primers_returned": len(primers),
        "primers": primers,
    }


@bio_tool(
    name="gc_content",
    description="Calculate GC content percentage of a DNA sequence.",
    agent="bioinfo",
)
def gc_content(sequence: str) -> dict:
    """Calculate GC content of a DNA sequence.

    Args:
        sequence: DNA sequence string.

    Returns:
        Dict with GC percentage and nucleotide counts.
    """
    seq = sequence.strip().upper()
    seq = seq.replace("\n", "").replace(" ", "")

    # Remove non-standard bases for counting
    valid_bases = set("ATCG")
    clean_seq = "".join(b for b in seq if b in valid_bases)

    total = len(clean_seq)
    gc = clean_seq.count("G") + clean_seq.count("C")
    gc_pct = (gc / total * 100) if total > 0 else 0

    return {
        "length": total,
        "gc_content": round(gc_pct, 2),
        "a": clean_seq.count("A"),
        "t": clean_seq.count("T"),
        "c": clean_seq.count("C"),
        "g": clean_seq.count("G"),
        "other_bases": len(seq) - total,
    }
