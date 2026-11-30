import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "사진 복원 전문가 포트폴리오",
  description: "복원한 옛 사진과 전후 비교를 보여주고, 사진을 파일로 업로드할 수 있다. 방문자가 사진에 좋아요를 누를 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
