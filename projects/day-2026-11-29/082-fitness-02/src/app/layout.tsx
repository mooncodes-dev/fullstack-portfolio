import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "직장인 점심 스트레칭 페이지",
  description: "점심시간에 하는 스트레칭 루틴을 공유하고, 방문자가 루틴에 댓글을 남길 수 있다. 루틴에 좋아요를 누를 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
