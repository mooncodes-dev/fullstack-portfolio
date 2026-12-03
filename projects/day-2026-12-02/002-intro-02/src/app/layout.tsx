import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "나의 빈티지 카메라 수집 소개 페이지",
  description: "빈티지 카메라 수집품과 촬영 경험을 소개하고, 카메라 사진을 파일로 업로드할 수 있다. 방문자가 카메라에 댓글을 남길 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
