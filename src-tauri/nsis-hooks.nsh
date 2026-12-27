; mod. PL: the language window of the installer.
;
; ALWAYSSHOW: without it the window is skipped when an earlier version left its
; language in the registry. ALLLANGUAGES: without it NSIS hides the languages
; of another code page (Portuguese on a Polish Windows, Polish on a Brazilian
; one). The system language, or the one used last time, comes preselected;
; English when the system has none of the three.
!define MUI_LANGDLL_ALWAYSSHOW
!define MUI_LANGDLL_ALLLANGUAGES
!define MUI_LANGDLL_WINDOWTITLE "USKMaker mod. PL"
!define MUI_LANGDLL_INFO "Language / Język / Idioma"

; The program starts in the language picked here (installer_language in
; environment.rs), unless the user has already chosen one in the program.
!macro NSIS_HOOK_POSTINSTALL
  Push $0
  FileOpen $0 "$INSTDIR\installer-language.txt" w
  FileWrite $0 "$LANGUAGE"
  FileClose $0
  Pop $0
!macroend

!macro NSIS_HOOK_PREUNINSTALL
  Delete "$INSTDIR\installer-language.txt"
!macroend
