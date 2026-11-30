import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "동해 묵호등대 여행 페이지",
  description: "동해 묵호등대와 항구 풍경을 기록하고, 방문자가 기록에 댓글을 남길 수 있다. 장소에 좋아요를 누를 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
