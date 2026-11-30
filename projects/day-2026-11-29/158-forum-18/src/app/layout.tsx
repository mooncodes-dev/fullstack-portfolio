import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "뮤지컬 포럼",
  description: "뮤지컬의 넘버와 공연 후기를 토론하고, 공연 사진을 파일로 업로드할 수 있다. 방문자가 글에 좋아요를 누를 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
