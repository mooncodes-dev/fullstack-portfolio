import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "사운드 디자이너 포트폴리오 사이트",
  description: "사운드 디자이너의 사운드 작업과 녹음 파일을 포트폴리오로 보여주고, 음원 파일을 업로드할 수 있다. 방문자가 작업에 댓글을 남길 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
