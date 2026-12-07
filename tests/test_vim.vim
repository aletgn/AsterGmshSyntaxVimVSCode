let s:root = fnamemodify(expand('<sfile>:p'), ':h:h')
let s:runtimes = {'aster': 'codeaster', 'gmsh': 'gmsh'}
let s:languages = empty($SYNTAX_TEST_LANGUAGE) ? ['aster', 'gmsh'] : [$SYNTAX_TEST_LANGUAGE]
let &runtimepath = escape($VIMRUNTIME, ',')
for s:language in s:languages
  let &runtimepath = escape(s:root . '/vim/' . s:runtimes[s:language], ',') . ',' . &runtimepath
endfor
filetype on
syntax enable
set ignorecase

let s:catalogue_groups = {
      \ 'aster': '^aster\%(Procedure\|Computation\|Definition\|Assignment\|Io\|Macro\|Constructor\|Simple\|Factor\)$',
      \ 'gmsh': '^gmsh\%(Control\|Command\|Io\|Geometry\|Boolean\|Mesh\|Math\|Builtin\|Option\|FieldType\|FieldProperty\)$',
      \ }
let s:tests = json_decode(join(readfile(s:root . '/tests/highlighting.json'), "\n"))
let s:count = 0
for s:language in s:languages
  let s:fixture = s:tests[s:language]
  execute 'edit ' . fnameescape(s:root . '/tests/fixtures/' . s:fixture.file)
  call assert_equal(s:language, &filetype, s:fixture.file)
  for [s:line, s:needle, s:expected, s:unused, s:occurrence, s:span] in s:fixture.cases
    let s:start = 0
    for s:index in range(s:occurrence)
      let s:start = stridx(getline(s:line), s:needle, s:start) + 1
      if s:start == 0
        break
      endif
    endfor
    let s:label = printf('%s:%d %s', s:fixture.file, s:line, s:needle)
    if s:start == 0
      call assert_report('Missing fixture token: ' . s:label)
      continue
    endif
    for s:column in range(s:start, s:start + s:span - 1)
      let s:group = synIDattr(synID(s:line, s:column, 1), 'name')
      if s:expected is v:null
        call assert_notmatch(s:catalogue_groups[s:language], s:group, s:label)
      else
        call assert_equal(s:expected, s:group, s:label)
      endif
    endfor
    let s:count += 1
  endfor
endfor

if !empty(v:errors)
  for s:error in v:errors
    echomsg s:error
  endfor
  cquit
endif
echomsg printf('%d Vim highlighting checks passed', s:count)
quitall!
