// Programmes de laboratoire compilés par clang : boucles, switch, goto irréductible, exceptions. Jamais exécutés.
extern "C" int verifier(int); extern "C" int effet(int); extern "C" int autre(int);
extern "C" int garde(int m, int n) { int t = 0; if (!verifier(m)) return -1; for (int i = 0; i < n; i++) { if (i % 3 == 0) continue; t += effet(m + i); } return t; }
extern "C" int contourne(int m) { if (m > 10) { if (verifier(m)) return effet(m); } else return effet(m); return 0; }
extern "C" int cas_multiples(int m) { switch (m) { case 1: return effet(1); case 5: return autre(2); case 90: verifier(3); return effet(m); default: return 0; } }
extern "C" int cas_gardes(int m) { if (!verifier(m)) return 0; switch (m) { case 1: return effet(1); case 5: return autre(2) + effet(4); default: return 0; } }
extern "C" int irreductible(int m, int n) { if (m) goto b; a: autre(n); if (n > 3) return effet(n); b: verifier(m); n++; goto a; }
extern "C" int exceptions(int m) { try { return verifier(m); } catch (...) { return effet(m); } }
extern "C" int imbrique(int n) { int s = 0; for (int i = 0; i < n; i++) for (int j = 0; j < i; j++) { if (autre(j)) break; if (verifier(j)) s += effet(j); } return s; }
