import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "하동 벚꽃 여행 페이지",
  description: "하동의 벚꽃 명소와 봄 풍경을 기록하고, 방문자가 기록에 댓글을 남길 수 있다. 명소에 좋아요를 누를 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
