--[[
Tables, and the PDF's front page.

Pipes in code: a table cell writes | as \| so that it does not end the cell,
and Pandoc keeps the backslash in code, where GitHub drops it. Drop it here,
in both outputs.

Tables: size the columns by content, as a browser does. Without this,
Pandoc divides a table's width by the dashes in its separator row, so a column
of short values drawn with long dashes crowds out the one beside it. A table
whose longest words cannot all fit side by side may break its identifiers
after an underscore or comma, or between a lower-case and an upper-case
letter, in the PDF: SENSOR0_SECONDARY_RESET_DETECT_L, sensorConditionedImage.

Colour: [text]{.colour-red} is coloured text, and a table cell whose only content
is a span, [text]{.fill-green}, is a coloured cell (the span's text stays in
it). The names are in COLOURS; the site's stylesheet has the same ones.

FIXME: ::: {.fixme} ... ::: is a block with a yellow bar and the title FIXME
(``title="..."`` changes it), drawn like a callout in the PDF.

Header cells: shaded in the PDF, as the site's stylesheet shades them, and
centred when they span columns.

Front page: index.qmd is the website's alone, but Quarto still gives the PDF
its (empty) chapter heading.
]]

-- name = {fill, text}: a pale shade to fill a cell behind black text, and a dark
-- one for text on white. Keep doc.scss in step (tests/test_book.py checks).
local COLOURS = {
  green = { "#7aff3e", "#1b7f3b" },
  yellow = { "#fff046", "#9a7b00" },
  pink = { "#fc7dbf", "#c2185b" },
  red = { "#ff8a80", "#d32f2f" },
  orange = { "#ffc266", "#c25100" },
  blue = { "#8ec5ff", "#1565c0" },
  grey = { "#b0b3b2", "#666666" },
}

-- The colour a span's classes name, as ``fill`` or ``colour``.
local function colour_of(span, kind)
  for _, class in ipairs(span.classes) do
    local name = class:match("^" .. kind .. "%-(%a+)$")
    if name and COLOURS[name] then
      return name, COLOURS[name][kind == "fill" and 1 or 2]
    end
  end
end

-- Advance widths, in thousandths of an em, of the printable ASCII characters
-- (32 to 126) in the PDF's body font, STIX Two Text. From fonttools:
--   f = TTFont("fonts/STIXTwoText-Regular.otf"); cmap = f.getBestCmap()
--   [round(1000 * f["hmtx"][cmap[c]][0] / f["head"].unitsPerEm) for c in range(32, 127)]
local BODY = {
  235, 283, 334, 573, 495, 692, 736, 187, 343, 343, 410, 720, 245, 315, 245, 387,
  495, 495, 495, 495, 495, 495, 495, 495, 495, 495, 245, 245, 701, 720, 701, 411,
  905, 718, 618, 670, 730, 626, 588, 720, 777, 357, 396, 702, 585, 895, 742, 737,
  569, 737, 659, 504, 603, 752, 680, 944, 664, 647, 594, 347, 385, 347, 480, 512,
  222, 480, 522, 446, 539, 464, 307, 484, 577, 285, 263, 542, 283, 852, 576, 514,
  537, 521, 380, 395, 315, 570, 481, 749, 479, 483, 458, 312, 267, 312, 557,
}
-- In em: every character of Inconsolata, the code font; any other character
-- (✓, ≤, Greek); the text's width, 6.5 in of 10 pt; a cell's insets, 6 pt a
-- side, and its rule (template.typ); and, where the columns are cut to fit,
-- room round each column's longest word for bold headers and kerning.
local MONO, OTHER = 0.5, 0.5
local TEXT_WIDTH = 46.8
local PAD = 1.24
local SLACK = 0.3

local function char_width(cp, mono)
  if cp == 0x200B then
    return 0
  elseif mono then
    return MONO
  elseif cp >= 32 and cp <= 126 then
    return BODY[cp - 31] / 1000
  end
  return OTHER
end

-- A cell's width on one line, and the widths of the pieces it may break
-- into: at spaces, and with ``crowded`` after each underscore too.
local function measure(contents, crowded)
  local total, words, word = 0, {}, 0
  local function finish()
    if word > 0 then
      table.insert(words, word)
    end
    word = 0
  end
  local function text(s, mono)
    for _, cp in utf8.codes(s) do
      local w = char_width(cp, mono)
      total = total + w
      if cp == 32 or cp == 0x200B then
        finish()
      else
        word = word + w
        if crowded and cp == 95 and not mono then
          finish()
        end
      end
    end
  end
  pandoc.Blocks(contents):walk {
    Str = function(str) text(str.text, false) end,
    Code = function(code) text(code.text, true) end,
    Math = function(math) text(math.text, false) end,
    Space = function() text(" ", false) end,
    SoftBreak = function() text(" ", false) end,
    LineBreak = finish,
  }
  finish()
  return total, words
end

-- Every column gets its longest cell if all fit, else its longest word plus a
-- cut of what is left in proportion to what it wants. Also returns whether
-- every cell fits on one line, and whether the longest words do not fit side
-- by side. With ``crowded``, identifiers may break after underscores, and a
-- header wraps at its spaces rather than claim width the body cells need.
local function shares(tbl, crowded)
  local n = #tbl.colspecs
  local want, need = {}, {}
  for i = 1, n do
    want[i], need[i] = 0, 0
  end
  local rows = pandoc.List {}
  rows:extend(tbl.head.rows)
  local head_rows = #rows
  for _, body in ipairs(tbl.bodies) do
    rows:extend(body.body)
  end
  -- How many more rows a cell from a row above still covers, per column: a
  -- row under a row span has no cell there, so its cells start further right.
  local covered = {}
  for i = 1, n do
    covered[i] = 0
  end
  for r, row in ipairs(rows) do
    local col = 1
    for _, cell in ipairs(row.cells) do
      while col <= n and covered[col] > 0 do
        col = col + 1
      end
      if cell.col_span == 1 and col <= n then
        local total, words = measure(cell.contents, crowded)
        if not (crowded and r <= head_rows) then
          want[col] = math.max(want[col], total)
        end
        for _, word in ipairs(words) do
          need[col] = math.max(need[col], word)
        end
      end
      for c = col, math.min(col + cell.col_span - 1, n) do
        covered[c] = cell.row_span
      end
      col = col + cell.col_span
    end
    for i = 1, n do
      covered[i] = math.max(covered[i] - 1, 0)
    end
  end
  local room = TEXT_WIDTH - PAD * n
  local sum_want, sum_need = 0, 0
  for i = 1, n do
    want[i] = math.max(want[i], need[i])
    sum_want, sum_need = sum_want + want[i], sum_need + need[i]
  end
  local fits, crowded = sum_want <= room, sum_need >= room
  if not fits and not crowded then
    sum_want, sum_need = 0, 0
    for i = 1, n do
      need[i] = need[i] + SLACK
      want[i] = math.max(want[i], need[i])
      sum_want, sum_need = sum_want + want[i], sum_need + need[i]
    end
  end
  local result = {}
  for i = 1, n do
    if sum_want <= room then
      result[i] = want[i] / room
    elseif sum_need >= room then
      result[i] = need[i] / sum_need
    else
      result[i] = (need[i] + (want[i] - need[i]) * (room - sum_need) / (sum_want - sum_need)) / room
    end
  end
  return result, fits, crowded
end

-- Typst sizes a table that fits on its own (auto columns); one that does not
-- gets the shares, widened by the padding a Typst column's width includes.
-- A column with no alignment of its own is left-aligned, as on the site;
-- Typst would centre it, as the figure around the table is.
function Table(tbl)
  tbl = tbl:walk { Code = function(code) code.text = code.text:gsub("\\|", "|") return code end }
  local typst = quarto.doc.is_format("typst")
  -- A cell that is one span of a fill colour takes the colour itself.
  local function colour_cells(rows)
    for _, row in ipairs(rows) do
      for _, cell in ipairs(row.cells) do
        local block = #cell.contents == 1 and cell.contents[1]
        local span = block and (block.t == "Plain" or block.t == "Para")
          and #block.content == 1 and block.content[1]
        if span and span.t == "Span" then
          local name, hex = colour_of(span, "fill")
          if name then
            cell.contents = { pandoc.Plain(span.content) }
            if typst then
              cell.attributes["typst:fill"] = string.format('rgb("%s")', hex)
            else
              cell.classes:insert("fill-" .. name)
            end
          end
        end
      end
    end
  end
  colour_cells(tbl.head.rows)
  for _, body in ipairs(tbl.bodies) do
    colour_cells(body.body)
  end
  colour_cells(tbl.foot.rows)
  for _, row in ipairs(tbl.head.rows) do
    for _, cell in ipairs(row.cells) do
      -- A heading over several columns is centred over them.
      if cell.col_span > 1 then
        cell.alignment = "AlignCenter"
      end
      -- Shaded, as on the site, so a table stands apart from the prose. Typst
      -- repeats the header, fill and all, on every page a table continues onto.
      if typst then
        cell.attributes["typst:fill"] = "header-fill"
      end
    end
  end
  if not typst then
    return tbl
  end
  local share, fits, crowded = shares(tbl, false)
  if crowded then
    -- A zero-width space after each underscore or comma, and between a
    -- lower-case and an upper-case letter, lets Typst break there.
    tbl = tbl:walk { Str = function(str)
      str.text = str.text:gsub("[_,]", "%0\u{200B}"):gsub("(%l)(%u)", "%1\u{200B}%2")
      return str
    end }
    share, fits = shares(tbl, true)
  end
  local room = TEXT_WIDTH - PAD * #tbl.colspecs
  for i, spec in ipairs(tbl.colspecs) do
    local align = spec[1] == "AlignDefault" and "AlignLeft" or spec[1]
    tbl.colspecs[i] = { align, not fits and (share[i] * room + PAD) / TEXT_WIDTH or nil }
  end
  return tbl
end

-- Coloured text. The site's stylesheet colours the span; Typst is handed the
-- colour, round the span's own content.
function Span(span)
  local name, hex = colour_of(span, "colour")
  if name and quarto.doc.is_format("typst") then
    local inlines = pandoc.List { pandoc.RawInline("typst", string.format('#text(fill: rgb("%s"))[', hex)) }
    inlines:extend(span.content)
    inlines:insert(pandoc.RawInline("typst", "]"))
    return inlines
  end
end

function Div(div)
  if not div.classes:includes("fixme") then
    return
  end
  local title = div.attributes.title or "FIXME"
  if quarto.doc.is_format("typst") then
    local blocks = pandoc.List { pandoc.RawBlock("typst",
      string.format('#callout(title: [%s], icon_color: rgb("#d4a017"), body: [', title)) }
    blocks:extend(div.content)
    blocks:insert(pandoc.RawBlock("typst", "])"))
    return blocks
  end
  div.content:insert(1, pandoc.Div({ pandoc.Plain({ pandoc.Str(title) }) }, pandoc.Attr("", { "fixme-title" })))
  return div
end

function Header(h)
  if quarto.doc.is_format("typst") and h.level == 1 and #h.content == 0 then
    return {}
  end
end
