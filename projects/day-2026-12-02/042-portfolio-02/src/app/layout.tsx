import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "3D 아트 포트폴리오",
  description: "3D 모델링 작업물과 렌더링 이미지를 소개하고, 이미지를 파일로 업로드할 수 있다. 방문자가 작품에 댓글을 남길 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
