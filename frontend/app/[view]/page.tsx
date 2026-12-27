import { notFound } from "next/navigation";
import Workspace from "../../components/Workspace";
export default async function Page({
  params,
}: {
  params: Promise<{ view: string }>;
}) {
  const { view } = await params;
  if (
    ![
      "hindi",
      "regional",
      "results",
      "similar",
      "sentiment",
      "performance",
      "methodology",
    ].includes(view)
  )
    notFound();
  return <Workspace view={view} />;
}
