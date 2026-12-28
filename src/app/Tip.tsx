/** The "?" of a field. A click on it must not tick the box of its label, and the
 *  text has to reach the keyboard and screen readers (from 2.17.0 of the author). */
export default function Tip({ text }: { text: string }) {
  return (
    <span className="tip-mark" role="img" tabIndex={0} aria-label={text} title={text} onClick={(e) => e.preventDefault()}>?</span>
  );
}
