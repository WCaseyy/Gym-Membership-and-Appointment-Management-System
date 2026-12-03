const search = document.querySelector('#directory-search')
if (search) {
  const directory = search.closest('.admin-directory')
  const groups = [...directory.querySelectorAll('.directory-group')]
  const empty = directory.querySelector('#directory-empty')
  if (groups.length) search.hidden = false
  search.addEventListener('input', () => {
    const term = search.value.trim().toLocaleLowerCase()
    let visible = 0
    for (const group of groups) {
      const groupMatch = group.querySelector('h2').textContent.toLocaleLowerCase().includes(term)
      let matches = 0
      for (const item of group.querySelectorAll('li')) {
        const name = item.querySelector('a:not(.model-add)')?.textContent || item.textContent
        item.hidden = !groupMatch && !name.toLocaleLowerCase().includes(term)
        if (!item.hidden) matches++
      }
      group.hidden = matches === 0
      visible += matches
    }
    empty.hidden = visible > 0
  })
}
