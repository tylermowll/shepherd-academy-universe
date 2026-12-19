import { lazy, memo, Suspense } from "react";

function FormulaSource({ source }: { source: string }) {
  return <span>{source}</span>;
}

const InlineMath = lazy(() =>
  import("./InlineMath").catch(() => ({ default: FormulaSource })),
);

/** Restricted formatting only: text, bold, code and bounded inline math. */
export const SafeText = memo(function SafeText({
  text,
  maxCharacters = 6000,
}: {
  text: string;
  maxCharacters?: 6000 | 50000;
}) {
  return (
    <div className="explanation">
      {Array.from(text)
        .slice(0, maxCharacters)
        .join("")
        .split(/(\*\*[^*\n]{1,500}\*\*|`[^`\n]{1,500}`|\$[^$\n]{1,1000}\$)/g)
        .map((part, i) => {
          // Only captured delimiters satisfy the length and single-line rules.
          if (i % 2 === 0) return <span key={i}>{part}</span>;
          if (part.startsWith("**"))
            return <strong key={i}>{part.slice(2, -2)}</strong>;
          if (part.startsWith("`"))
            return <code key={i}>{part.slice(1, -1)}</code>;
          return (
            <Suspense key={i} fallback={<FormulaSource source={part} />}>
              <InlineMath source={part} />
            </Suspense>
          );
        })}
    </div>
  );
});
