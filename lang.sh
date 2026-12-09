# Message language for the shell scripts: German, Czech, otherwise English.
# Taken from HP200_LANG, else LC_ALL / LC_MESSAGES / LANG (sudo keeps LANG).
case "${HP200_LANG:-${LC_ALL:-${LC_MESSAGES:-${LANG:-}}}}" in
 de*) HP200_LANG=de ;;
 cs*) HP200_LANG=cs ;;
 *) HP200_LANG=en ;;
esac
# msg ENGLISH GERMAN CZECH: print the text for the selected language.
msg() {
 case $HP200_LANG in
  de) printf '%s\n' "$2" ;;
  cs) printf '%s\n' "$3" ;;
  *) printf '%s\n' "$1" ;;
 esac
}
