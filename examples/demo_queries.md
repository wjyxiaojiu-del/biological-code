# Biological Code - Demo Queries

These queries work without any API key (use local tools only):

## Sequence Analysis (no API needed)
```
分析这段DNA序列：
>test_gene
ATGAAATTTGGCCCTATGAAATTTGGCCCTATGAAATTTGGCCCT
```

```
翻译这段DNA序列为蛋白质：
ATGAAATTTGGCCCTATGAAATTT
```

```
找到这段序列的ORF：
ATGCGATCGATCGATCGATCGATCGATCGATCGATCGATCGATCGATCG
```

## These queries need DEEPSEEK_API_KEY:

## PubMed Search
```
Search PubMed for recent papers on CRISPR gene editing
```

```
帮我找几篇关于ferroptosis铁死亡的最新文献
```

## Experiment Design
```
设计一个CRISPR敲除TP53基因的实验方案，使用HCT116细胞系
```

```
Design PCR primers to amplify the BRCA1 exon 11 region
```

## Literature Review
```
Summarize recent advances in CAR-T cell therapy for solid tumors
```

```
总结近5年mRNA疫苗技术的主要进展
```

## Structure & Pathway
```
查看TP53蛋白的AlphaFold预测结构
```

```
找到KEGG中与细胞凋亡相关的信号通路
```

## These queries need PDF files:

## PDF Paper Parser
```
bio pdf path/to/paper.pdf
```

## CAJ Paper Parser (Chinese CNKI papers)
```
bio pdf path/to/paper.caj
```
