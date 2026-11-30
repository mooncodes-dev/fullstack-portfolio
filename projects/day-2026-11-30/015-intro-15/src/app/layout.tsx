import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "나의 겨울 산행 도전 소개 페이지",
  description: "겨울 산행 도전과 설경 산행을 소개하고, 산행 사진을 파일로 업로드할 수 있다. 방문자가 산행 기록에 댓글을 남길 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
