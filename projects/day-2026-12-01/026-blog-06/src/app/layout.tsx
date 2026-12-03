import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "나의 업사이클링 공예 블로그",
  description: "업사이클링 공예 작품과 제작 과정을 기록하고, 작품 사진을 파일로 업로드할 수 있다. 방문자가 글에 좋아요를 누를 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
