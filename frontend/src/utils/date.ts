/** Local calendar date as YYYY-MM-DD, matching the backend's local `date.today()`. */
export function todayIso(date = new Date()) {
  const month = String(date.getMonth() + 1).padStart(2, '0')
  const day = String(date.getDate()).padStart(2, '0')
  return `${date.getFullYear()}-${month}-${day}`
}
