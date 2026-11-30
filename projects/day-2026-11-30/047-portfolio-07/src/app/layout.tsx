import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "인테리어 포트폴리오",
  description: "꾸민 방과 인테리어 전후 사진을 정리하고, 방 사진을 파일로 업로드할 수 있다. 방문자가 포트폴리오에 댓글을 남길 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
