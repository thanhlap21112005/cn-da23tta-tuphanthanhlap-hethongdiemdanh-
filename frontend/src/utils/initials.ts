/** Up to two uppercase initials for an avatar, e.g. "admin1" -> "AD", "Nguyễn Văn An" -> "NA". */
export function initials(name: string | undefined | null) {
  const words = (name ?? '').trim().split(/\s+/).filter(Boolean)
  if (!words.length) return '?'
  const letters = words.length > 1 ? words[0][0] + words[words.length - 1][0] : words[0].slice(0, 2)
  return letters.toLocaleUpperCase('vi')
}
