import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "나의 목공 DIY 소개 페이지",
  description: "목공 DIY 프로젝트와 만든 가구를 소개하고, 가구 사진을 파일로 업로드할 수 있다. 방문자가 가구에 댓글을 남길 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
