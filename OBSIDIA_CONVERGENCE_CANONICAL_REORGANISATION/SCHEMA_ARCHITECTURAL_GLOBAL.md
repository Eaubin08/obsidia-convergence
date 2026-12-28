# Schéma architectural global

```mermaid
flowchart TB
  F([Fondateur ou personne habilitée])

  subgraph B["B · Interface — aucune autorité"]
    UI[Navigation, espaces, pages]
    RUST[Hôte Rust : terminaux, fichiers, assistants]
    SVC[Service local Python]
  end

  subgraph E["E · Adaptateurs"]
    AD[Adaptateurs P1, organes, Gmail, GitHub]
  end

  subgraph A["A · P1 — prépare, contrôle, trace"]
    CLI[Porte unique P1]
    PREP[Préparation et contrat]
    ADM[Admissibilité constitutionnelle]
    PRE[PRE]
    ACT[Écriture gouvernée]
    POST[POST]
    REC[Binder, reçus, Merkle]
  end

  subgraph C["C · Transversal"]
    IR[Représentation IR L2, traduction]
    CT[Contrats, modèle d'organisation]
  end

  subgraph D["D · Organes utilisés par P1"]
    KX{{KX108 — seule autorité}}
    SG[Sigma — avis]
    OB[Obsidure — propositions]
    BR[Brody et mémoire]
  end

  subgraph G["G · Chantiers indépendants"]
    JV[Jarvis]
    UWG[Universal World Graph]
    WP[World Physique et Éducation]
  end

  X[[Attestations extérieures : C132, C26]]

  F --> UI --> RUST --> SVC --> AD --> PREP
  RUST --> CLI --> PREP
  F -. accord humain exact .-> PRE
  PREP --> IR
  PREP --> CT
  PREP -. dormant .-> ADM -. dormant .-> PRE
  PREP --> PRE
  SG -. avis .-> PRE
  OB -. proposition .-> PREP
  AD --> BR
  X -. absente .-> PRE
  PRE -- demande --> KX
  KX -- HOLD aujourd'hui --> PRE
  KX -. ALLOW non libéré .-> ACT
  ACT --> POST --> REC
  UI -. référence .-> JV
  UI -. référence .-> UWG
  UI -. référence .-> WP
```

Traits pleins : liaison construite, éprouvée en laboratoire. Pointillés : avis, référence, liaison dormante ou non libérée.
