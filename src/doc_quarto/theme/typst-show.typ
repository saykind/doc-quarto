// Hands the book to template.typ's conf(), with the values from _quarto.yml.
// A Quarto template partial, in place of the book format's own.
#import "/template.typ": *

#show: conf.with(
  title: [$title$],
  date: [$date$],
  version: [$doc-version$],
  document-number: [$doc-number$],
  eco: [$doc-eco$],
  approved-by: [$doc-approved-by$],
  generated-by: [$doc-generated-by$],
  organization: [$doc-organization$],
  notice: [$doc-notice$],
  authors: ($for(by-author)$([$it.name.literal$], [$it.email$]),$endfor$),
)
