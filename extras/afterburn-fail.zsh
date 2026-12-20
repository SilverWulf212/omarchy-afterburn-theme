# afterburn-fail.zsh - red-hot "command failed" flash for zsh. The zsh twin of afterburn-fail.bash.
# Part of the Afterburn subtle pack. Source it from ~/.zshrc:
#   [[ -f ~/.config/omarchy/themes/afterburn/extras/afterburn-fail.zsh ]] && source ...
#
# Same effects, settings and skips as afterburn-fail.bash (see there): after a failed command, one short
# animation (burn, cascade, dissolve, sparks) on a line showing "✗ <command>  exit N", then the line is
# erased. Truecolor when COLORTERM is truecolor/24bit, otherwise the nearest xterm-256 colour.
# FAIL_FX from afterburn.conf, colours from the theme-set hook's palette.env, both re-read on mtime.
#
# zsh differences: preexec says a command ran and hands over its text (no history read, no \# trick);
# zsh gives every precmd hook the real $? and $pipestatus, so the hook's place in precmd_functions does not
# matter and Starship still sees the exit code. No forks at all: zstat for mtimes, zselect for the frame delay
# (falls back to sleep when the modules are missing).

# No -t 1 here: setups such as Powerlevel10k's instant prompt redirect stdout while ~/.zshrc runs. precmd checks it.
if [[ -o interactive && -z ${__AFTERBURN_FAIL_HOOKED-} ]]; then
  typeset -g __AFTERBURN_FAIL_HOOKED=1
  typeset -g __AFTERBURN_FAIL_MTIME= __AFTERBURN_PAL_MTIME= __AFTERBURN_FAIL_FX=random __AFTERBURN_MOTION=full
  typeset -g __AFB_RAN=0 __AFB_CMD=
  typeset -g __AFB_FRAMES=8 __AFB_DELAY_CS=5   # 8 frames, 50 ms each
  typeset -ga __AFB_CASCADE=('▀' '▄' '_' '.') __AFB_DISSOLVE=('▓' '▒' '░')
  typeset -ga __AFB_SPARKS=('✦' '✧' '·' '⋅') __AFB_BURN=()
  typeset -g __AFB_FLARE __AFB_EMBER __AFB_RUST __AFB_ASH
  zmodload -F zsh/stat b:zstat 2>/dev/null
  zmodload zsh/zselect 2>/dev/null

  # Every function starts with emulate -L zsh: your options (ksh_arrays, ...) must not change indexing here.
  __afterburn_fail_mtime() {   # $1 file -> REPLY (mtime, or "missing")
    emulate -L zsh
    local -a m
    if zmodload -e zsh/stat && zstat -A m +mtime -- "$1" 2>/dev/null; then REPLY=$m[1]
    elif [[ -e $1 ]]; then REPLY=$(stat -c %Y -- "$1" 2>/dev/null) || REPLY=missing
    else REPLY=missing; fi
  }

  __afterburn_fail_load_conf() {
    emulate -L zsh
    local conf=${XDG_CONFIG_HOME:-$HOME/.config}/afterburn/afterburn.conf k v REPLY
    __afterburn_fail_mtime "$conf"
    [[ $REPLY == "$__AFTERBURN_FAIL_MTIME" ]] && return 0
    __AFTERBURN_FAIL_MTIME=$REPLY
    __AFTERBURN_FAIL_FX=random
    __AFTERBURN_MOTION=full
    [[ -r $conf ]] || return 0
    while IFS='=' read -r k v || [[ -n $k ]]; do
      if [[ $k == FAIL_FX ]]; then
        v=${v%%\#*}
        __AFTERBURN_FAIL_FX=${v//[[:space:]]/}
      elif [[ $k == MOTION ]]; then
        v=${v%%\#*}
        __AFTERBURN_MOTION=${v//[[:space:]]/}
      fi
    done < "$conf"
  }

  # SGR sequence for an RGB colour in REPLY: truecolor when COLORTERM is truecolor/24bit,
  # otherwise the nearest xterm-256 colour (6x6x6 cube or 24-step grey ramp).
  __afterburn_fail_color() {
    emulate -L zsh
    local r=$1 g=$2 b=$3
    local -a lv
    local -i ri gi bi dr dg db d best=16 bestd=100000000 cr cg cb n gv
    if [[ ${COLORTERM-} == truecolor || ${COLORTERM-} == 24bit ]]; then
      REPLY=$'\e[38;2;'"${r};${g};${b}m"
      return 0
    fi
    lv=(0 95 135 175 215 255)
    for (( ri = 0; ri < 6; ri++ )); do
      cr=${lv[ri+1]}; dr=$(( cr - r ))
      for (( gi = 0; gi < 6; gi++ )); do
        cg=${lv[gi+1]}; dg=$(( cg - g ))
        for (( bi = 0; bi < 6; bi++ )); do
          cb=${lv[bi+1]}; db=$(( cb - b ))
          d=$(( dr*dr + dg*dg + db*db ))
          if (( d < bestd )); then bestd=$d; best=$(( 16 + 36*ri + 6*gi + bi )); fi
        done
      done
    done
    for (( n = 0; n < 24; n++ )); do
      gv=$(( 8 + 10*n ))
      d=$(( (gv-r)*(gv-r) + (gv-g)*(gv-g) + (gv-b)*(gv-b) ))
      if (( d < bestd )); then bestd=$d; best=$(( 232 + n )); fi
    done
    REPLY=$'\e[38;5;'"${best}m"
  }

  __afterburn_fail_load_palette() {
    emulate -L zsh
    local pal=${XDG_STATE_HOME:-$HOME/.local/state}/afterburn/palette.env k v REPLY
    __afterburn_fail_mtime "$pal"
    REPLY="$REPLY:${COLORTERM-}"
    [[ $REPLY == "$__AFTERBURN_PAL_MTIME" ]] && return 0
    __AFTERBURN_PAL_MTIME=$REPLY
    __afterburn_fail_color 255 196 138; __AFB_FLARE=$REPLY
    __afterburn_fail_color 255 90 31; __AFB_EMBER=$REPLY
    __afterburn_fail_color 122 62 22; __AFB_RUST=$REPLY
    __afterburn_fail_color 94 91 85; __AFB_ASH=$REPLY
    if [[ -r $pal ]]; then
      while IFS='=' read -r k v || [[ -n $k ]]; do
        [[ ${#v} == 6 && $v != *[^0-9a-fA-F]* ]] || continue
        __afterburn_fail_color $((16#${v:0:2})) $((16#${v:2:2})) $((16#${v:4:2}))
        v=$REPLY
        case $k in
          FLARE) __AFB_FLARE=$v ;; EMBER) __AFB_EMBER=$v ;;
          RUST) __AFB_RUST=$v ;; ASH) __AFB_ASH=$v ;;
        esac
      done < "$pal"
    fi
    __AFB_BURN=("$__AFB_FLARE" "$__AFB_EMBER" "$__AFB_RUST" "$__AFB_ASH")
  }

  # $1 exit code, $2 effect name, $3 command text (already truncated).
  __afterburn_fail_play() {
    emulate -L zsh
    local rc=$1 fx=$2 cmd=$3 text out ch
    local -i n i f s
    local -a offs
    text="✗ ${cmd}  exit ${rc}"
    n=${#text}
    for (( i = 1; i <= n; i++ )); do
      if [[ $fx == burn ]]; then
        offs[i]=$(( (i - 1) * 3 / n + RANDOM % 2 ))   # left to right, with jitter
      else
        offs[i]=$(( RANDOM % 4 ))                     # random order
      fi
    done
    for (( f = 0; f < __AFB_FRAMES; f++ )); do
      out=$'\r\e[2K'
      for (( i = 1; i <= n; i++ )); do
        ch=${text[i]}
        s=$(( f - offs[i] ))
        if (( s < 0 )); then
          out+="${__AFB_FLARE}${ch}"
          continue
        fi
        case $fx in
          burn)     if (( s < 4 )); then out+="${__AFB_BURN[s+1]}${ch}"; else out+=' '; fi ;;
          cascade)  if (( s < 4 )); then out+="${__AFB_EMBER}${__AFB_CASCADE[s+1]}"; else out+=' '; fi ;;
          dissolve) if (( s < 3 )); then out+="${__AFB_EMBER}${__AFB_DISSOLVE[s+1]}"; else out+=' '; fi ;;
          sparks)   if (( s < 4 )); then out+="${__AFB_BURN[s+1]}${__AFB_SPARKS[s+1]}"; else out+=' '; fi ;;
        esac
      done
      print -rn -- "$out"
      if zmodload -e zsh/zselect; then zselect -t $__AFB_DELAY_CS; else sleep 0.05; fi
    done
    print -rn -- $'\r\e[2K'
  }

  # preexec: a command is about to run. An empty Enter runs no preexec, so it never replays a failure.
  __afterburn_fail_preexec() {
    emulate -L zsh
    __AFB_RAN=1
    __AFB_CMD=$1
  }

  __afterburn_fail_precmd() {
    local rc=$?   # first: emulate would reset it
    emulate -L zsh
    local ran=$__AFB_RAN
    __AFB_RAN=0
    (( ran && rc != 0 && rc != 130 && rc != 148 )) || return 0
    [[ -o interactive && -t 1 && -z ${NO_MOTION+x} ]] || return 0
    local LC_ALL=C.UTF-8   # so ${#text} and ${text[i]} count characters
    local theme=
    { read -r theme < "$HOME/.local/state/omarchy/current/theme.name" } 2>/dev/null
    [[ $theme == afterburn || $theme == afterburn-* ]] || return 0
    [[ -f ${XDG_CONFIG_HOME:-$HOME/.config}/afterburn/afterburn.conf ]] || return 0
    __afterburn_fail_load_conf
    [[ $__AFTERBURN_FAIL_FX == off || ${__AFTERBURN_MOTION:-full} == reduced ]] && return 0
    __afterburn_fail_load_palette
    local cmd=${__AFB_CMD//[[:cntrl:]]/}
    cmd=${cmd[1,40]}
    [[ -n $cmd ]] || cmd=command
    case $__AFTERBURN_FAIL_FX in
      burn|cascade|dissolve|sparks) __afterburn_fail_play "$rc" "$__AFTERBURN_FAIL_FX" "$cmd" ;;
      *) local -a fxs=(burn cascade dissolve sparks); __afterburn_fail_play "$rc" "${fxs[RANDOM % 4 + 1]}" "$cmd" ;;
    esac
    return 0
  }

  # The source guard above installs these once, including on minimal zsh builds.
  typeset -ga preexec_functions precmd_functions
  preexec_functions+=(__afterburn_fail_preexec)
  precmd_functions+=(__afterburn_fail_precmd)
fi
