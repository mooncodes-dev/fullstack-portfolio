import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "나의 천체 관측 소개 페이지",
  description: "천체 관측 기록과 찍은 달·별 사진을 소개하고, 사진을 파일로 업로드할 수 있다. 방문자가 사진에 댓글을 남길 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
