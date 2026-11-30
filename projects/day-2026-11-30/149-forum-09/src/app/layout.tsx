import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "캠핑 요리 장비 포럼",
  description: "캠핑 요리 장비 추천과 사용 후기를 나누고, 장비 이름으로 게시글을 검색할 수 있다. 방문자가 게시글에 좋아요를 누를 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
