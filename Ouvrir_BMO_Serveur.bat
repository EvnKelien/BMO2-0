@echo off
rem ================================================================
rem  BMO 2.0 - Ouverture pour les UTILISATEURS
rem
rem  MODIFIEZ L'ADRESSE CI-DESSOUS une seule fois, avec l'adresse
rem  du PC serveur affichee par Lancer_Serveur_BMO.bat.
rem  Exemple : set "ADRESSE=http://10.1.2.33:5000"
rem ================================================================
set "ADRESSE=http://192.168.1.25:5000"

title BMO 2.0
start "" %ADRESSE%
