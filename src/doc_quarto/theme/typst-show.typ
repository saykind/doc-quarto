// Hands the book to template.typ's conf(), with the values from _quarto.yml.
// A Quarto template partial, in place of the book format's own.
#import "/template.typ": *

#show: conf.with(
  title: [$title$],
  version: [$doc-version$],
  document-number: [$doc-number$],
  organization: [$doc-organization$],
  notice: [$doc-notice$],
  authors: ($for(by-author)$([$it.name.literal$], [$it.email$]),$endfor$),
)
