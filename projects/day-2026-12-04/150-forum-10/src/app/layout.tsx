import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "천체 사진 포럼 사이트",
  description: "천체 사진 촬영 팁과 작품을 나누는 포럼으로, 방문자가 게시글에 좋아요를 누를 수 있다. 천체 이름으로 게시글을 검색할 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
