import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "7080 추억의 가요 감상 페이지",
  description: "7080년대 추억의 가요와 가수를 기록하고, 방문자가 곡에 댓글을 남길 수 있다. 곡에 좋아요를 누를 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
