@echo off
chcp 65001 >nul
rem OBSIDIA P1 - terminal produit (non souverain). Double-clic : ouvre une fenetre ou la commande "obsidia" est prete.
set "PATH=%~dp0..\cli;%PATH%"
title OBSIDIA - terminal
echo.
echo   OBSIDIA - terminal produit (il ne decide rien : le noyau KX108 reste seul decideur)
echo.
echo   obsidia approbations         voir les demandes a approuver
echo   obsidia approuver APR-XXXX   approuver une demande (vous retapez un code)
echo   obsidia refuser APR-XXXX     refuser une demande
echo   obsidia etat                 les 27 fonctions et leur statut
echo   obsidia --help               toute l aide
echo.
echo   Le serveur doit tourner (START_P1_PRODUCT.ps1).
echo.
cmd /k
