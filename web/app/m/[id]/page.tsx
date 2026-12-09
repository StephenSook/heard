import { redirect } from "next/navigation";
import { isClipId } from "../../../lib/share.mjs";

interface Props {
  params: Promise<{ id: string }>;
}

export default async function SharePage({ params }: Props) {
  const { id } = await params;
  if (isClipId(id)) {
    redirect("/?clip=" + encodeURIComponent(id));
  }
  return (
    <main style={{ padding: "2rem" }}>
      <p>That link is not a Heard clip.</p>
      <p><a href="/">Go to Heard</a></p>
    </main>
  );
}
