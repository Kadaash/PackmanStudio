# Neo Device Build Workflow

## Overview

This document describes the end-to-end build and delivery workflow for Neo device software loads. Verifone provides two separate component builds — **ADK** and **XPI** — which are always kept as **independent loads** and never merged together.

| Component | Treatment |
|-----------|-----------|
| **ADK**   | Used as-is. No modifications. Transferred directly to device. |
| **XPI**   | Goes through a multi-step preparation, signing, and assembly process. |

> **Note:** The ADK build is never modified. It is received from Verifone and transferred directly to the target device without any changes.

---

## End-to-End XPI Workflow

```mermaid
flowchart TD
    A([Receive Raw XPI Build\nfrom Verifone]) --> B

    subgraph PRE["🔐 Pre-Processing — Verifone Signing Portal"]
        B[Sign usr1 components\nwith NCR Certificates]
    end

    B --> C

    subgraph PREP["📦 Custom Package Preparation"]
        C[Create config package\ne.g. zzz-configusr1\ncontaining config.usr1]
        C --> D[Create forms package\nlogos & UI artifacts]
        D --> E[Rename packages &\nedit meta files\ncontrol + remove]
    end

    E --> F

    subgraph NEO["🔧 Neo-Specific Build Step — packman"]
        F[Run packman build\nGenerates hash values\nUpdates manifest.json &\nchangeset.json in .inf.tgz]
    end

    F --> G

    subgraph SIGN2["🔐 Post-Build Signing — Verifone Portal"]
        G[Sign newly built\ncustom packages\nvia Verifone portal]
    end

    G --> H

    subgraph FINAL["📬 Final Assembly"]
        H[Merge signed custom packages\nwith signed Verifone XPI build]
    end

    H --> I([✅ Final Deliverable\nReady for Device Load])

    style PRE fill:#fff3cd,stroke:#ffc107
    style PREP fill:#d1ecf1,stroke:#17a2b8
    style NEO fill:#f8d7da,stroke:#dc3545
    style SIGN2 fill:#fff3cd,stroke:#ffc107
    style FINAL fill:#d4edda,stroke:#28a745
```

---

## Phase 1 — Pre-Processing (Verifone Signing Portal)

The raw XPI build is received from Verifone and the `usr1` components must be signed before any custom work begins.

**Steps:**
1. Receive the raw XPI build from Verifone.
2. Upload the `usr1` components to the **Verifone signing portal**.
3. Sign them using **NCR certificates** (NCR-issued signing credentials).

The signed XPI `usr1` output is held aside until the final assembly step.

---

## Phase 2 — Custom Package Preparation

Custom packages are created by NCR to deliver configuration files, forms, and UI assets alongside the Verifone XPI build.

### 2a. Config Package (`config.usr1`)

- A package is created containing the `config.usr1` file.
- Packages are named with a **`zzz` prefix** (or similar convention) to control load order on the device — ensuring they are applied after the base XPI components.
- Example: `zzNCR-configusr1`, `zzzNCR-WLANconfigusr1`

### 2b. Forms Package

- A separate package is created for **forms** — containing logos, HTML UI screens, images, and other UI artifacts.
- Example: `zzNCR-HTMLS`

### 2c. Rename & Edit Meta Files

After initial package creation, the packages must be renamed and their internal metadata updated:

| File | What to Update |
|------|----------------|
| `control` | Package name, target userspace, version number |
| `remove`  | Package name, target userspace, version number |

> **Important:** The `control` and `remove` files must be kept consistent with each other and with the actual package contents.

---

## Phase 3 — Neo-Specific Build Step (packman)

> ⚠️ **This step is required for Neo devices only.**

Neo devices require that packages contain cryptographic hash values embedded in the bundle metadata. The **packman build process** handles this automatically.

**What packman does:**
- Computes hash values for all package contents.
- Updates `manifest.json` inside the `.inf.tgz` with the correct hashes.
- Updates `changeset.json` inside the `.inf.tgz` to reflect the new content state.

**How to run:**
Use the packman build toolchain (e.g. via `packman.py` or the Packman Build Service) targeting the custom packages prepared in Phase 2.

```
packman build <package_dir>
```

After this step, the packages are considered "built" and ready for signing.

---

## Phase 4 — Post-Build Signing (Verifone Portal)

The newly built custom packages (output of the packman build step) must be signed via the **Verifone signing portal** before they can be loaded onto a device.

- Upload each built custom package to the Verifone signing portal.
- Sign using the appropriate NCR certificates.
- Download the signed packages.

> **Note:** This is a second, separate signing pass — distinct from the initial `usr1` signing in Phase 1. The custom packages did not exist yet during Phase 1.

---

## Phase 5 — Final Assembly

With all components signed, the final deliverable is assembled by merging:

| Input | Source |
|-------|--------|
| Signed Verifone XPI build (with signed `usr1`) | Phase 1 output |
| Signed custom config package(s) | Phase 4 output |
| Signed custom forms/UI package(s) | Phase 4 output |

The merged output is the **final XPI load** ready for deployment to Neo devices.

---

## Summary: ADK vs XPI Handling

```mermaid
flowchart LR
    V([Verifone]) -->|ADK Build| ADK[ADK Load\nNo changes\nDirect transfer]
    V -->|XPI Build| XPI[XPI Workflow\nSigning + Custom Packages\n+ packman build\n+ Final merge]

    ADK --> D([Neo Device])
    XPI --> D

    style ADK fill:#d4edda,stroke:#28a745
    style XPI fill:#d1ecf1,stroke:#17a2b8
```

> ADK and XPI are **always kept as separate loads**. They are never merged together.

---

## Key Concepts Reference

| Term | Description |
|------|-------------|
| **ADK** | Verifone Application Development Kit build — used as-is |
| **XPI** | Verifone XPI payment application build — requires custom preparation |
| **usr1** | User space 1 — the target userspace for NCR-signed components |
| **`zzz` prefix** | Naming convention for custom packages to control load order |
| **packman build** | Tool that computes hashes and updates `manifest.json` / `changeset.json` in `.inf.tgz` |
| **`.inf.tgz`** | Internal bundle metadata archive containing `manifest.json` and `changeset.json` |
| **Verifone signing portal** | Verifone's web-based signing service for NCR certificate signing |
| **NCR certificates** | NCR-issued certificates used to sign packages for NCR-deployed devices |
